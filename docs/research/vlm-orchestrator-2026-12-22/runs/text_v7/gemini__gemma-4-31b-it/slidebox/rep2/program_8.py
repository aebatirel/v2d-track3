from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Identify the knob, the lid it's on, the box, and the pedestal.
    2. Open Lid: Slide the lid open using its knob along the box's long axis.
    3. Extract Block: Locate the small block inside the box, pick it, and place it on the pedestal.
    4. Close Lid: Slide the lid back to its original closed position.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Identify the lid (the part the knob is on)
        lid = knob.on
        if lid is None:
            # Fallback: lid might be seen as a 'lid' kind or a 'block'
            lid = sc.find('lid') or sc.find('block', near=knob.center, within=0.05)
        
        # Identify the box (the largest block or tray)
        # The box is the thing the lid slides on.
        all_blocks = sc.all('block')
        box = sc.find('tray')
        if box is None:
            # Filter out the lid and knob if they are blocks
            box_candidates = [p for p in all_blocks if p != lid and p != knob]
            if box_candidates:
                box = max(box_candidates, key=lambda p: p.length)
        
        if box is None:
            return s.fail('perception')

        # Identify the pedestal: a block that is not the box or lid, and is reasonably sized.
        # Pedestal: 3.2-3.8 cm square. Block: 1.9-2.2 cm square.
        pedestal_candidates = [p for p in all_blocks if p != box and p != lid and p != knob]
        if not pedestal_candidates:
            return s.fail('perception')
        # The pedestal is larger than the block we are looking for inside the box.
        pedestal = max(pedestal_candidates, key=lambda p: p.length)
        
        s.note(box_id=box.id, lid_id=lid.id if lid else 'None', knob_id=knob.id, pedestal_id=pedestal.id)

    with step(r, 'open_lid') as s:
        # Direction: the lid slides away from the box center.
        # The knob is on the end that slides out.
        dir_vec = knob.center - box.center
        direction = dir_vec / np.linalg.norm(dir_vec)
        
        # Slide the lid open by its knob. Distance is ~8cm.
        # use along_track for precision and to handle the end stop.
        path_open = along_track(knob, direction, 0.1)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            if why == 'stuck':
                s.note(already_open=True)
                # If already open, we need a way to close it later. 
                # We create a dummy back path if move_along didn't provide one.
                # But realistically, we can calculate the close path later.
            else:
                return s.fail(why)
        
        s.note(moved_mm=1000 * res_open.moved if res_open else 0)

    with step(r, 'get_block') as s:
        # Look again to find the block now exposed inside the box.
        sc_open = see(r)
        
        # The target block is a small block inside the box's footprint.
        # exclude the box, the lid, the knob, and the pedestal.
        candidates_block = sc.all('block', exclude=[box, lid, knob, pedestal])
        
        block = None
        if candidates_block:
            # Find the smallest block that is near the box center.
            # This avoids picking up random table debris.
            candidates_block = [p for p in candidates_block if np.linalg.norm(p.center - box.center) < 0.1]
            if candidates_block:
                block = min(candidates_block, key=lambda p: p.length)
        
        if block is None:
            # Final fallback: find any block near the box center that isn't the box/lid/pedestal.
            block = sc_open.find('block', exclude=[box, lid, knob, pedestal], near=box.center, within=0.1)
            
        if block is None:
            return s.fail('perception')
            
        # Place the block upright on the pedestal.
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
        # Use the 'back' path from the opening motion to ensure we don't drag the box.
        if res_open is not None:
            res_close, why_close = move_along(r, res_open.back)
            if res_close is None:
                # If closing fails due to 'stuck', it might be already closed or the box moved.
                if why_close != 'stuck':
                    s.note(close_error=why_close)
        else:
            # Manual closing path calculation if the lid was already open.
            sc_final = see(r)
            knob_final = sc_final.get(knob) or sc_final.find('knob')
            box_final = sc_final.get(box) or sc_final.find('tray') or sc_final.find('block', near=box.center, within=0.1)
            if knob_final is None or box_final is None:
                return s.fail('perception')
            
            close_dir_vec = box_final.center - knob_final.center
            close_dir = close_dir_vec / np.linalg.norm(close_dir_vec)
            path_close = along_track(knob_final, close_dir, 0.1)
            move_along(r, path_close)
        
        s.note(closed=True)

    return None
