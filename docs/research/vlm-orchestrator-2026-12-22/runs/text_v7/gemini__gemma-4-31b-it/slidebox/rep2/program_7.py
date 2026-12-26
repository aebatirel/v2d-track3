from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Find the knob, the box, and the pedestal.
    2. Open Lid: Slide the lid open by its knob using the box's long axis for direction.
    3. Extract Block: Identify the small block exposed inside the box, pick it,
       and place it on the pedestal.
    4. Close Lid: Slide the lid back using the exact inverse of the opening motion
       to avoid dragging the box.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Box and lid are both long blocks (~11cm).
        # Pedestal is medium (~3.5cm). Block is small (~2cm).
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        # Identify the box (the largest block)
        box = max(all_blocks, key=lambda p: p.length)
        
        # Identify the pedestal (the smaller block that is not the box or lid)
        # The lid is usually identified as a block if not seen as knob.on.
        # Let's find the block that is neither the box nor very long.
        candidates_pedestal = [p for p in all_blocks if p != box and p.length < 0.07]
        if not candidates_pedestal:
            return s.fail('perception')
        pedestal = max(candidates_pedestal, key=lambda p: p.length)
        
        s.note(box_id=box.id, knob_id=knob.id, pedestal_id=pedestal.id)

    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # Direction is the box's axis that points towards the knob.
        if box.axis is None:
            # Fallback to knob-box vector if axis is missing
            dir_vec = knob.center - box.center
            direction = dir_vec / np.linalg.norm(dir_vec)
        else:
            dot = (knob.center - box.center) @ box.axis
            direction = box.axis if dot > 0 else -box.axis
        
        # Slide the lid open. It slides out about 8cm.
        # move_along is used with along_track to handle the end stop.
        path_open = along_track(knob, direction, 0.1)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            # If it didn't move, it might be already open.
            if why == 'stuck':
                s.note(already_open=True)
                # We still need a res_open object for res_open.back later
                # but we can't use it if move_along failed.
                # We'll handle the close step carefully.
                res_open = None 
            else:
                return s.fail(why)
        
        s.note(moved_mm=1000 * res_open.moved if res_open else 0)

    with step(r, 'get_block') as s:
        # Look again to find the block now exposed inside.
        sc_open = see(r)
        
        # The block is the smallest block seen that isn't the box or pedestal.
        candidates_block = [p for p in sc_open.all('block', exclude=[box, pedestal]) if p.length < 0.05]
        if not candidates_block:
            # Fallback: search for any small block near the box.
            block = sc_open.find('block', exclude=[box, pedestal], near=box.center, within=0.1)
            if block is None:
                return s.fail('perception')
        else:
            block = min(candidates_block, key=lambda p: p.length)
            
        # Place the block upright on the pedestal.
        dest = place_on(pedestal, block)
        
        # Use pick_for to ensure the grasp allows for the target placement.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_id=block.id)

    with step(r, 'close_lid') as s:
        # To avoid dragging the box, use the exact path back from the open motion.
        if res_open is not None:
            res_close, why_close = move_along(r, res_open.back)
            if res_close is None and why_close != 'stuck':
                s.note(close_warning=why_close)
        else:
            # If res_open was None (already open), we must calculate a closing path.
            sc_final = see(r)
            knob_final = sc_final.get(knob) or sc_final.find('knob')
            box_final = sc_final.get(box) or sc_final.find('block', near=box.center)
            if knob_final is None or box_final is None:
                return s.fail('perception')
            
            # Direction from knob back to box center.
            close_dir_vec = box_final.center - knob_final.center
            close_dist = np.linalg.norm(close_dir_vec)
            if close_dist > 0.01:
                close_dir = close_dir_vec / close_dist
                path_close = along_track(knob_final, close_dir, close_dist + 0.01)
                move_along(r, path_close)
        
        s.note(closed=True)

    return None

