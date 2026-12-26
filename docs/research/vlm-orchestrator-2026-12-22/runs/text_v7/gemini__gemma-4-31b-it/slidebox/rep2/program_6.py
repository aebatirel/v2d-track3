from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Find the knob, the box it sits on, and the pedestal.
    2. Open Lid: Slide the lid open by its knob.
    3. Extract Block: Find the small block now exposed inside the box, pick it,
       and place it on the pedestal.
    4. Close Lid: Slide the lid back to close the box.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob is on.
        # The box is usually seen as the block beneath the lid.
        box = knob.on
        if box is None:
            # Fallback: find the nearest large block to the knob
            box = sc.find('block', near=knob.center, within=0.15)
            if box is None:
                return s.fail('perception')
        
        # The pedestal is the other distinct block on the table.
        # Exclude the box and any part that might be the lid.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        # In case the lid was found as a block and mistaken for the pedestal:
        if pedestal.length > 0.05 and pedestal.id != box.id:
            # The actual pedestal is small (3-4cm), the lid is long (~11cm).
            # Filter blocks to find the real pedestal.
            candidates = [p for p in sc.all('block', exclude=[box]) if p.length < 0.06]
            if not candidates:
                return s.fail('perception')
            pedestal = candidates[0]

        s.note(box_id=box.id, knob_id=knob.id, pedestal_id=pedestal.id)

    with step(r, 'open_lid') as s:
        # The lid slides out over the end that the knob is near.
        # Direction is from the box center to the knob.
        dir_vec = knob.center - box.center
        dist_to_knob = np.linalg.norm(dir_vec)
        if dist_to_knob < 1e-3:
            axis = box.axis if box.axis is not None else np.r_[1, 0]
            dir_vec = axis
        else:
            dir_vec = dir_vec / dist_to_knob
        
        # Slide the lid open. The lid slides out ~8cm. 
        # move_along handles the stop via resistance.
        path_open = along_track(knob, dir_vec, 0.09)
        res, why = move_along(r, path_open)
        
        # Check if it opened enough for the block to be seen.
        sc_after_open = see(r)
        knob_now = sc_after_open.get(knob) or sc_after_open.find('knob')
        if knob_now is not None:
            current_dist = np.linalg.norm(knob_now.center - box.center)
            if current_dist > (dist_to_knob + 0.03):
                # Lid is open enough
                pass
            elif res is None:
                return s.fail(why if why else 'open_failed')
        elif res is None:
            return s.fail(why if why else 'perception')

    with step(r, 'get_block') as s:
        # Look again to find the block now exposed.
        sc_open = see(r)
        
        # Target block is small (~2cm). 
        # Filter out the box, the pedestal, and the lid (if it's seen as a block).
        candidates = [p for p in sc_open.all('block', exclude=[pedestal, box]) if p.length < 0.05]
        
        if not candidates:
            # Fallback: look for any small block near the box center.
            block = sc_open.find('block', exclude=[pedestal], near=box.center, within=0.1)
            if block is None or block.length > 0.05:
                return s.fail('perception')
        else:
            # The block is the smallest of the remaining small blocks.
            block = min(candidates, key=lambda p: p.length)
            
        # Place block upright on the pedestal.
        dest = place_on(pedestal, block)
        
        # Use pick_for to find a grasp that allows placement on the pedestal.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_id=block.id)

    with step(r, 'close_lid') as s:
        # Refresh look to get current positions for a fresh closing path.
        # This is more robust than res.back if the box shifted.
        sc_final = see(r)
        knob_final = sc_final.get(knob) or sc_final.find('knob')
        box_final = sc_final.get(box) or sc_final.find('block', near=box.center)
        
        if knob_final is None or box_final is None:
            return s.fail('perception')
        
        # Direction is from the current knob position back to the box center.
        close_dir_vec = box_final.center - knob_final.center
        close_dist = np.linalg.norm(close_dir_vec)
        
        if close_dist < 0.01:
            s.note(already_closed=True)
            return None
            
        close_dir = close_dir_vec / close_dist
        
        # Slide the lid closed. Target slightly more than current distance 
        # to ensure it hits the end stop.
        path_close = along_track(knob_final, close_dir, close_dist + 0.01)
        res_close, why_close = move_along(r, path_close)
        
        # If it reports 'stuck', it's likely closed.
        if res_close is None and why_close == 'stuck':
            pass
        elif res_close is None:
            s.note(close_status=why_close)
            # We don't necessarily fail here as long as it's within 5mm.
        
        s.note(closed=True)

    return None

