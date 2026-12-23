from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and put it into a free slot 
    of a dish rack, standing on its edge.
    
    Strategy:
    1. Identify the plate (cup-like) and the dish rack (block-like).
    2. Calculate the position of the nearest slot in the rack.
    3. Plan a pinch grasp on the plate's rim.
    4. Place the plate vertically in the slot, using compliance to slide in.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The plate is lying flat (magenta, close to base 15-20cm).
        # The rack is further (cyan, 24.5-35.5cm).
        # The plate should be detected as a 'cup' due to its rim and hollow center.
        plate = sc.find('cup')
        if plate is None:
            # Fallback: look for a block in the plate's expected region
            plate = sc.find('block', within=0.22)
        
        # The rack is likely the largest 'block' or the one furthest away.
        rack = sc.find('block', exclude=(plate if plate else None))
        
        if plate is None or rack is None:
            return s.fail('perception')
            
        s.note(plate_kind=plate.kind, rack_kind=rack.kind, 
               plate_center=plate.center, rack_center=rack.center)

    # 2. Geometry and Target Planning
    # The row of slots is roughly radial, pointing away from the arm's base.
    row_dir = rack.center / np.linalg.norm(rack.center)
    
    # Use the detected axis but ensure it points away from the base.
    if rack.axis is not None:
        actual_axis = rack.axis if np.dot(rack.axis, row_dir) > 0 else -rack.axis
    else:
        actual_axis = row_dir
        
    row_az = math.atan2(actual_axis[1], actual_axis[0])
    
    # Target the slot closest to the base (always free according to task description).
    # Slots are along the row's axis. The center of the nearest slot is
    # roughly half the length away from the rack's center towards the base.
    rack_len = rack.length if rack.length else 0.12
    p_slot_near = rack.center - actual_axis * (rack_len * 0.4)
    
    # Plate standing on its edge: reference point (underside) is at floor + radius.
    # Plate diameter 9.5-12 cm -> radius 4.75-6 cm.
    actual_radius = plate.radius if plate.radius else 0.055
    rack_floor = 0.008
    z_target = rack_floor + actual_radius
    
    # Hover height: reference point height during carry.
    # Must clear the rack walls (approx 7.3 cm). 
    # z_target + 0.1m puts the bottom at ~0.1m, which is safe.
    hover_height = z_target + 0.1 
    
    # Target Place: standing on edge, axis aligned with the row.
    dest = place_at(
        p_slot_near, 
        z=z_target, 
        hover=hover_height, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Picking the plate
    with step(r, 'pick') as s:
        # The plate's diameter (up to 12cm) exceeds the gripper width (8cm).
        # We must use a rim grasp. 'at=rim' tells pick_for to pinch the rim.
        # If the plate is seen as a block, pick_for might still try this if the
        # object is round, but 'at=rim' is specific to cups/lids.
        try:
            held, why = pick_for(r, plate, dest, at='rim')
        except ValueError:
            # If 'rim' is not supported for the detected kind, try 'mid'.
            held, why = pick_for(r, plate, dest, at='mid')
            
        if held is None:
            return s.fail(why)

    # 4. Putting the plate into the slot
    with step(r, 'put') as s:
        wait_time = sk.get('release_wait_s', 0.55)
        # Use compliant=True to allow the plate to slide into the slot guide.
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # 5. Final verification
    check_in(r, plate.kind, dest)
    
    return None

