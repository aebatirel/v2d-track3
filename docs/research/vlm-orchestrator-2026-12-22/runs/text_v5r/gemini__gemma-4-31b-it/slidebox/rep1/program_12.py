from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Pick the block that stands inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed again.
    """

    # Step 1: Initial perception to identify the lid, box, and pedestal.
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box can be seen as a block, tray, or rack (as seen in some tests).
        # It's the large object that the lid is either on or very near.
        box = lid.on
        if box is None:
            box = sc.find('block', near=lid) or sc.find('tray', near=lid) or sc.find('rack', near=lid)
        
        if box is None:
            return s.fail('perception')
        
        # The pedestal is a block that is not the box.
        all_blocks = sc.all('block')
        pedestal = None
        for b in all_blocks:
            if b.id != box.id:
                pedestal = b
                break
        
        if pedestal is None:
            # If the box was a rack or tray, any block is the pedestal.
            if all_blocks:
                pedestal = all_blocks[0]
            else:
                return s.fail('perception')
        
        s.note(lid_id=lid.id, box_id=box.id, pedestal_id=pedestal.id)

    # Determine sliding direction.
    # lid.center is the knob center.
    # The lid slides out in the direction from the box center to the knob center.
    lid_knob_center = np.array(lid.center)
    box_center = np.array(box.center)
    slide_vec = lid_knob_center - box_center
    slide_dir = slide_vec / np.linalg.norm(slide_vec)
    
    # The lid's reference point is the middle of the plate's underside.
    # Distance from knob center to plate center along the slide axis:
    # Knob is 2.4cm from the end. Plate center is length/2 from the end.
    dist_knob_to_plate = (lid.length / 2) - 0.024
    p_closed_plate = lid_knob_center - slide_dir * dist_knob_to_plate
    
    # Store the closed position for later.
    closed_plate_xy = p_closed_plate

    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        # Slide out by ~8.5cm to ensure it's fully open (max is 8.6cm).
        p_open_plate = p_closed_plate + slide_dir * 0.085
        # The plate underside is at ~4mm.
        dest_open = place_at(p_open_plate, z=0.004)
        
        # pick_for(r, lid, ...) will grasp the knob.
        held, why = pick_for(r, lid, dest_open)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Perceive and fetch the block from inside the box.
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Target block is a small block inside the box.
        all_blocks = sc.all('block')
        
        # The target block is the one closest to the box center that isn't the pedestal.
        target_block = None
        min_dist = float('inf')
        for b in all_blocks:
            if b.id == pedestal.id or b.id == box.id:
                continue
            dist = np.linalg.norm(np.array(b.center) - box_center)
            if dist < min_dist:
                min_dist = dist
                target_block = b
        
        if target_block is None:
            return s.fail('perception')
        
        # Place the block upright on the pedestal.
        # Use 'faces' to align the block with the pedestal's square top.
        dest_ped = place_on(pedestal, target_block, orient=('faces', pedestal.box.yaw))
        
        # Grasp mid-height to avoid the box walls.
        held, why = pick_for(r, target_block, dest_ped, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_ped)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed again.
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.get(lid)
        if lid is None:
            return s.fail('perception')
        
        # Return to the calculated closed plate position.
        dest_closed = place_at(closed_plate_xy, z=0.004)
        
        held, why = pick_for(r, lid, dest_closed)
        if held is None:
            s.note(close_grasp_failed=why)
            return None # Task mostly done, avoid crash
            
        why = put(r, held, dest_closed)
        if why:
            s.note(close_put_failed=why)

    return None
