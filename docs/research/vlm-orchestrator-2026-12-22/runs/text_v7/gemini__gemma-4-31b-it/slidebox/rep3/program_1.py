from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    """
    
    # Phase 1: Perception - Find the box, lid, and pedestal
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        all_blocks = sc.all('block')
        
        if lid is None or len(all_blocks) < 2:
            return s.fail('perception')
        
        # The box is the larger block, the pedestal is the smaller one
        # Box: ~11x9 cm, Pedestal: ~3.5x3.5 cm
        box = max(all_blocks, key=lambda b: b.length * b.width)
        pedestal = min(all_blocks, key=lambda b: b.length * b.width)
        
        if box is None or pedestal is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, lid_id=lid.id)

    # Phase 2: Open the lid
    # The lid slides along its long side (lid.axis). 
    # It slides out over the end that the knob is near.
    # lid.center is the knob center.
    with step(r, 'open_lid') as s:
        # Vector from box center to knob center
        v_slide = lid.center - box.center
        v_norm = np.linalg.norm(v_slide)
        if v_norm < 0.001:
            return s.fail('perception')
        
        d_raw = v_slide / v_norm
        # Project the slide direction onto the lid's axis to get the exact sliding vector
        proj = d_raw @ lid.axis
        direction = np.sign(proj) * lid.axis
        
        # Distance to open is 7.8-8.6 cm. 0.086 is a safe upper limit.
        # move_along stops at resistance (the end stop).
        res, why = move_along(r, along_track(lid, direction, 0.086))
        if res is None:
            return s.fail(why)
        
        s.note(opened_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block is inside the box, so it should be the block nearest the box center
        # excluding the box itself and the pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        
        if block is None:
            return s.fail('perception')
        
        # Define place on the pedestal
        # block is square 2cm, pedestal is square 3.5cm. 
        # place_on handles centering on the base's center.
        dest = place_on(pedestal, block)
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)
        
        s.note(block_id=block.id)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Use the inverse path provided by the move_along result
        res_close, why_close = move_along(r, res.back)
        if res_close is None:
            return s.fail(why_close)
        
        s.note(closed_mm=1000 * res_close.moved)

    return None

