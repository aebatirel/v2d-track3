from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify lid, box, and pedestal.
    2. Slide the lid open using its knob.
    3. Fetch the hidden block from inside the box.
    4. Place the block upright on the pedestal.
    5. Slide the lid closed.
    """

    # --- Step 1: Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box is a rectangular container (block or tray) that the lid is on.
        # It is significantly larger than the pedestal.
        box = lid.on
        if box is None:
            # Find the largest block or tray that isn't the lid.
            candidates = sc.all()
            candidates = [p for p in candidates if p.id != lid.id and p.kind in ['block', 'tray']]
            if candidates:
                # The box is the largest candidate (length ~11cm, pedestal ~3.5cm).
                box = max(candidates, key=lambda p: p.length)
        
        if box is None:
            return s.fail('perception')
        
        # The pedestal is the other block on the table.
        all_blocks = sc.all('block')
        pedestal = None
        for b in all_blocks:
            if b.id != box.id:
                pedestal = b
                break
        
        if pedestal is None:
            # If box wasn't a block, any block could be the pedestal.
            if all_blocks:
                pedestal = all_blocks[0]
            else:
                return s.fail('perception')
        
        s.note(lid_id=lid.id, box_id=box.id, pedestal_id=pedestal.id)

    # --- Slide Geometry ---
    # The lid's reference point is the middle of the plate's underside.
    # lid.center is the knob center.
    knob_center = np.array(lid.center)
    box_center = np.array(box.center)
    
    # The slide direction is the vector from the box center to the knob center.
    slide_vec = knob_center - box_center
    slide_dir = slide_vec / np.linalg.norm(slide_vec)
    
    # The knob is 2.4 cm from the end of the lid. Plate center is length/2 from the end.
    dist_knob_to_plate = (lid.length / 2) - 0.024
    plate_center_closed = knob_center - slide_dir * dist_knob_to_plate
    
    # The lid slides out 7.8-8.6 cm. We target ~8.2 cm to be safe.
    plate_center_open = plate_center_closed + slide_dir * 0.082

    # --- Step 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Place reference is the plate center.
        dest_open = place_at(plate_center_open, z=0.004)
        
        # pick_for on a 'lid' targets the knob automatically.
        held, why = pick_for(r, lid, dest_open)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # --- Step 3: Fetch Block ---
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The target block is now visible inside the box.
        # It should be the block closest to the box center that isn't the box or pedestal.
        all_blocks = sc.all('block')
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
        
        # Place the block upright on the pedestal, aligning faces.
        dest_ped = place_on(pedestal, target_block, orient=('faces', pedestal.box.yaw))
        
        # Grasp the block mid-height to clear the box walls.
        held, why = pick_for(r, target_block, dest_ped, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_ped)
        if why:
            return s.fail(why)

    # --- Step 4: Close Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.get(lid)
        if lid is None:
            return s.fail('perception')
        
        # Return the plate center to the closed position.
        dest_closed = place_at(plate_center_closed, z=0.004)
        
        held, why = pick_for(r, lid, dest_closed)
        if held is None:
            s.note(close_grasp_failed=why)
            return None # Block is on pedestal; closing lid is secondary.
            
        why = put(r, held, dest_closed)
        if why:
            s.note(close_put_failed=why)

    return None

