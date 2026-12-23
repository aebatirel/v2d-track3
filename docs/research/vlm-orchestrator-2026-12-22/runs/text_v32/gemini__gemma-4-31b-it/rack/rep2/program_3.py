from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and put it into a free slot 
    of a dish rack, standing on its edge, without knocking out other plates.
    """

    # 1. Perception: Find the plate and the rack
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The dish rack is fixed, standing on its edge. 
        # It could be seen as a 'board' (thin standing object) or 'block'.
        rack = sc.find('board')
        if rack is None:
            rack = sc.find('block')
        
        # The plate is flat and round. It may be seen as a 'cup' (rim detected) 
        # or a 'tray' (low and long/wide).
        plate = sc.find('cup')
        if plate is None:
            plate = sc.find('tray')
        
        # Fallback: Identify by process of elimination
        if plate is None:
            for p in sc.parts:
                if p != rack:
                    plate = p
                    break
        
        if plate is None or rack is None:
            return s.fail('perception')
        
        # Sanity check on positions based on task description:
        # Plate: 15-20 cm from base. Rack: 24.5-35.5 cm from base.
        dist_plate = np.linalg.norm(plate.center)
        dist_rack = np.linalg.norm(rack.center)
        
        if dist_plate > dist_rack:
            # Likely swapped identification
            plate, rack = rack, plate
            
        s.note(plate_kind=plate.kind, rack_kind=rack.kind, 
               plate_center=plate.center, rack_center=rack.center)

    # 2. Calculate the target slot position and orientation
    # The rack's long axis corresponds to the row of slots.
    row_dir = rack.axis
    # Ensure row_dir points away from the arm's base axis (radial direction).
    if np.dot(row_dir, rack.center) < 0:
        row_dir = -row_dir
    
    # Calculate the azimuth of the row (required for the orientation goal).
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target a free slot. The farthest slots might be occupied, but the nearest is free.
    # The nearest slot's center is 24.5-27 cm from the base.
    # We project the rack's center direction and scale it to the average nearest slot distance.
    rack_unit_vec = rack.center / np.linalg.norm(rack.center)
    p_slot0 = rack_unit_vec * 0.255 
    
    # Target height:
    # The reference point of the plate is the middle of its underside.
    # When standing on its edge on the rack floor (8mm), the reference point 
    # is at: floor + plate_radius.
    rack_floor = 0.008
    plate_radius = plate.radius if plate.radius else 0.05  # fallback to 5cm
    z_target = rack_floor + plate_radius
    
    # Hover height must clear the rack's top walls (up to ~7.3 cm).
    # The plate is held vertically, so the bottom is at z_hover - plate_radius.
    # To clear 7.3cm: z_hover > 0.073 + 0.05 = 0.123m.
    hover_height = 0.20
    
    # Orientation: plate's axis must align with the row's direction.
    dest = place_at(
        p_slot0, 
        z=z_target, 
        hover=hover_height, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Pick the plate
    with step(r, 'pick') as s:
        # pick_for will choose a grasp (likely on the rim) that allows the vertical placement.
        held, why = pick_for(r, plate, dest)
        if held is None:
            return s.fail(why)

    # 4. Put the plate into the slot
    with step(r, 'put') as s:
        # Use the release_wait_s from sk to ensure the plate is stable.
        wait_time = sk.get('release_wait_s', 0.55)
        
        # Use compliant=True to help the plate slide into the slot if there is a slight offset.
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # 5. Final verification
    check_in(r, plate.kind, dest)
    
    return None
