from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and put it into a free slot 
    of a dish rack, standing on its edge.
    """

    # 1. Perception: Find the plate and the rack
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The dish rack is fixed in place and is a standing object, 
        # so it's almost certainly seen as a 'block'.
        rack = sc.find('block')
        
        # The plate is flat and round. Depending on the depth and rim detection,
        # it may be seen as a 'cup' (if the brim is detected as a rim)
        # or a 'tray' (if it's seen as a low, flat object).
        plate = sc.find('cup')
        if plate is None:
            plate = sc.find('tray')
        
        # Fallback: the plate is the part that isn't the rack.
        if plate is None:
            for p in sc.parts:
                if p != rack:
                    plate = p
                    break
        
        if plate is None or rack is None:
            return s.fail('perception')
        
        # Basic verification based on the task description:
        # Plate: dist 15-20 cm, az -55 to -28 deg.
        # Rack: dist 24-35 cm, az 0 to 18 deg.
        dist_plate = np.linalg.norm(plate.center)
        dist_rack = np.linalg.norm(rack.center)
        
        if dist_plate > dist_rack:
            # We probably swapped them.
            plate, rack = rack, plate
            
        s.note(plate_center=plate.center, rack_center=rack.center)

    # 2. Calculate the target slot position and orientation
    # The rack's long axis (rack.axis) corresponds to the row of slots.
    row_dir = rack.axis
    # Ensure row_dir points away from the arm's base axis (radial direction).
    if np.dot(row_dir, rack.center) < 0:
        row_dir = -row_dir
    
    # The nearest slot's center is roughly at the end of the rack closest to the base.
    # We offset by about 3cm from the edge to hit the center of the first slot.
    p_slot0 = rack.center - (rack.length / 2 - 0.03) * row_dir
    
    # Target height:
    # The reference point of the plate is the middle of its underside.
    # For a plate standing on its edge on the rack floor (8mm), 
    # the center is at height: floor + plate_radius.
    rack_floor = 0.008
    plate_radius = plate.radius if plate.radius else 0.05  # Default if radius not found
    z_target = rack_floor + plate_radius
    
    # Hover height must clear the rack's top walls (~7.3 cm).
    # Since the plate is carried vertically, its bottom is at z - radius.
    # To clear 7.3cm, z_hover > 0.073 + 0.05 = 0.123m.
    hover_height = 0.16
    
    # Orientation: plate's face must be within 30 deg of vertical and its axis
    # must align with the row's direction.
    dest = place_at(
        p_slot0, 
        z=z_target, 
        hover=hover_height, 
        orient=('axis', row_dir), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Pick the plate
    with step(r, 'pick') as s:
        # pick_for chooses a grasp that is compatible with the final Place.
        # For a flat plate to a vertical slot, it will grasp the brim/edge.
        held, why = pick_for(r, plate, dest)
        if held is None:
            return s.fail(why)

    # 4. Put the plate into the slot
    with step(r, 'put') as s:
        # Use the release_wait_s from sk to ensure the plate settles.
        wait_time = sk.get('release_wait_s', 0.55)
        # We use a small compliant descent or search if we were worried about 
        # exact slot alignment, but the library's put() is usually sufficient 
        # if the target is well-placed.
        why = put(r, held, dest, wait=wait_time)
        if why:
            return s.fail(why)

    # 5. Final verification
    # Check if a part of the same kind is now in the slot.
    check_in(r, plate.kind, dest)
    
    return None
