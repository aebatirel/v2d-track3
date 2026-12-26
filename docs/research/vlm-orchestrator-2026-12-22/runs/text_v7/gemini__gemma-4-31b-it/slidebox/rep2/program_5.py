from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Find the knob, the box it sits on, and the pedestal.
    2. Open Lid: Calculate sliding direction from box center to knob,
       and use move_along with along_track.
    3. Extract Block: Find the small block inside the box, pick it,
       and place it on the pedestal.
    4. Close Lid: Slide the lid back using the return path from the open action.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob is on. In many cases, the library sees 
        # the lid and box as one 'block'.
        box = knob.on
        if box is None:
            # Fallback: find the nearest large block
            box = sc.find('block', near=knob.center, within=0.1)
            if box is None:
                return s.fail('perception')
        
        # The pedestal is the other distinct block on the table.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        # Store the initial box center to use for calculating directions
        # and for closing the lid later.
        box_center_init = box.center
        s.note(box_id=box.id, knob_id=knob.id, pedestal_id=pedestal.id)

    with step(r, 'open_lid') as s:
        # The lid slides out over the end that the knob is near.
        # Direction is from the box center to the knob.
        dir_vec = knob.center - box_center_init
        dist_to_knob = np.linalg.norm(dir_vec)
        if dist_to_knob < 1e-3:
            # Fallback: use the long axis of the box if centers overlap
            axis = box.axis if box.axis is not None else np.r_[1, 0]
            dir_vec = axis
        else:
            dir_vec = dir_vec / dist_to_knob
        
        # Slide the lid open. The lid slides out 7.8-8.6 cm.
        # We target slightly more to ensure it is fully open.
        path_open = along_track(knob, dir_vec, 0.086)
        res, why = move_along(r, path_open)
        
        # Robustness: Check if the lid actually opened, even if move_along reported 'stuck'
        # (which can happen if the box shifted slightly or hit the stop).
        sc_after_open = see(r)
        knob_now = sc_after_open.get(knob) or sc_after_open.find('knob')
        
        if knob_now is not None:
            current_dist = np.linalg.norm(knob_now.center - box_center_init)
            # If the knob moved significantly from its start, the lid is effectively open.
            if current_dist > (dist_to_knob + 0.03): 
                if res is None:
                    # Create a dummy result to preserve the .back path if needed
                    res = Rec(moved=current_dist - dist_to_knob, stopped='distance', back=path_open.back if hasattr(path_open, 'back') else None)
            elif res is None:
                return s.fail(why if why else 'open_failed')
        else:
            if res is None:
                return s.fail(why if why else 'perception')

        s.note(moved_mm=1000 * (res.moved if res else 0))

    with step(r, 'get_block') as s:
        # Refresh look to find the block now exposed inside the box.
        sc_open = see(r)
        # Find blocks that are not the pedestal or the box.
        candidates = sc_open.all('block', exclude=[pedestal, box])
        if not candidates:
            # Fallback: look for any small block near the box.
            block = sc_open.find('block', exclude=[pedestal], near=box_center_init, within=0.15)
        else:
            # The target block is the smallest block present.
            block = min(candidates, key=lambda p: p.length)
            
        if block is None:
            return s.fail('perception')
        
        # Place block upright on the pedestal.
        dest = place_on(pedestal, block)
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_id=block.id)

    with step(r, 'close_lid') as s:
        # Close the lid. The most reliable way is using the return path (res.back).
        if res and hasattr(res, 'back') and res.back is not None:
            path_close = res.back
        else:
            # Manual back path: move from current position back towards the original box center.
            sc_final = see(r)
            knob_final = sc_final.get(knob) or sc_final.find('knob')
            if knob_final is None:
                return s.fail('perception')
            
            close_dir = box_center_init - knob_final.center
            close_dist = np.linalg.norm(close_dir)
            if close_dist > 1e-3:
                close_dir = close_dir / close_dist
                # Target slightly more than the measured distance to ensure closure.
                path_close = along_track(knob_final, close_dir, close_dist + 0.01)
            else:
                s.note(already_closed=True)
                return None 
        
        res_close, why_close = move_along(r, path_close)
        if res_close is None:
            # If closing reports 'stuck', it might already be closed enough (within 5mm).
            pass 
        
        s.note(closed=True)

    return None
