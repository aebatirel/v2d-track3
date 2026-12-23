from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and put it into a free slot 
    of a dish rack, standing on its edge.
    
    Strategy:
    1. Perceive the plate (magenta, near base) and the rack (cyan, further).
    2. Determine the row's direction (radial) and the position of the nearest slot.
    3. Plan a grasp on the plate that allows it to be placed vertically.
    4. Place the plate in the slot with compliance to avoid knocking existing plates.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The plate is flat (15-20cm from base) and likely detected as a 'cup' or 'block'.
        # We prefer 'cup' because a plate has a rim.
        plate = sc.find('cup', within=0.22)
        if plate is None:
            # Fallback to block if it's not seen as a cup.
            plate = sc.find('block', within=0.22)
        
        # The rack is further away (24.5-35.5cm from base) and is a 'block'.
        # We exclude the plate from being the rack.
        rack = sc.find('block', exclude=(plate,)) if plate else sc.find('block')
        
        if plate is None or rack is None:
            return s.fail('perception')
            
        s.note(plate_kind=plate.kind, rack_kind=rack.kind, 
               plate_center=plate.center, rack_center=rack.center)

    # 2. Geometry and Target Planning
    # The row of slots is roughly radial, pointing away from the arm's base.
    # The rack's center and its axis provide the row's orientation.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    
    if rack.axis is not None:
        # Use the rack's long axis and align it to point away from the base.
        axis = np.array(rack.axis)
        if np.dot(axis, row_dir) < 0:
            axis = -axis
        row_dir = axis / np.linalg.norm(axis)
        
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # The nearest slot's center is 24.5-27 cm from the base.
    # We use the average distance along the row direction.
    p_slot_near = row_dir * 0.257
    
    # Plate standing on its edge: reference point (underside) is at rack's floor height.
    rack_floor = 0.008
    z_target = rack_floor
    
    # Hover height: reference point height during carry.
    # Plate diameter is ~11 cm. To clear rack walls (~6 cm) and other plates,
    # the reference point must be high enough so the bottom of the plate clears.
    # sk['hover_clearance_over_dish_height'] is relative to plate diameter D.
    plate_dia = plate.radius * 2 if plate.radius else 0.11
    hover_offset = sk.get('hover_clearance_over_dish_height', 0.114) * plate_dia
    # Total height for reference point: floor + diameter + offset.
    hover_height = z_target + plate_dia + hover_offset
    
    # Target Place: standing on edge, axis aligned with the row.
    # orient=('axis', row_az) makes the plate's long axis (diameter) align with the row.
    dest = place_at(
        p_slot_near, 
        z=z_target, 
        hover=hover_height, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Picking the plate
    with step(r, 'pick') as s:
        # Use 'rim' grasp if detected as a cup; 'mid' otherwise.
        # This ensures we grip the edge of the plate.
        grasp_type = 'rim' if plate.kind == 'cup' else 'mid'
        try:
            held, why = pick_for(r, plate, dest, at=grasp_type)
        except ValueError:
            # Fallback to 'mid' if 'rim' is not applicable.
            held, why = pick_for(r, plate, dest, at='mid')
            
        if held is None:
            return s.fail(why)

    # 4. Putting the plate into the slot
    with step(r, 'put') as s:
        # Use the release wait time from sk.
        wait_time = sk.get('release_wait_s', 0.55)
        # Use compliant=True to allow the plate to slide into the slot.
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # 5. Final verification
    check_in(r, plate.kind, dest)
    
    return None

