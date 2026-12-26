from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Identify the knob, the box (large block), and the pedestal (small block).
    2. Open Lid: Slide the lid open using the knob.
    3. Extract Block: The box may now be perceived as a 'tray'. Identify the small 
       block inside and place it on the pedestal using a top-down grasp.
    4. Close Lid: Use the return path from the open action to slide the lid closed.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        all_blocks = sc.all('block')
        
        if not all_blocks or len(all_blocks) < 2:
            return s.fail('perception')
        
        # Box is the largest block; pedestal is the smaller one.
        box = max(all_blocks, key=lambda p: p.length)
        pedestal = min(all_blocks, key=lambda p: p.length)
        
        if knob is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis (u).
        u = box.box.u
        # The knob is at the end that slides out.
        direction = u if (knob.center - box.center) @ u > 0 else -u
        
        # Lid slides out 7.8-8.6 cm. 0.09m is a safe distance to reach the stop.
        path_open = along_track(knob, direction, 0.09, feature=knob)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            if why == 'stuck':
                s.note(already_open=True)
            else:
                return s.fail(why)
        else:
            s.note(moved_mm=1000 * res_open.moved)

    with step(r, 'get_block') as s:
        # Look again: the box may now be seen as a 'tray' (open top).
        sc_open = see(r)
        all_blocks_open = sc_open.all('block')
        
        # The target block is the smallest block (approx 2cm).
        # The pedestal is slightly larger (approx 3.5cm).
        # The lid might be seen as a block (approx 11cm).
        # We filter for small blocks to isolate the block and the pedestal.
        small_blocks = [p for p in all_blocks_open if p.length < 0.04]
        
        if not small_blocks:
            return s.fail('perception')
        
        # The block is smaller than the pedestal.
        block = min(small_blocks, key=lambda p: p.length)
        
        # Check that it is indeed the block (~2cm) and not the pedestal (~3.5cm).
        # If the smallest is too large, perception failed.
        if block.length > 0.03:
            return s.fail('perception')
            
        # Goal: Block stands on the pedestal.
        dest = place_on(pedestal, block)
        
        # Use at='top' to avoid colliding with the box walls while lifting.
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_id=block.id)

    with step(r, 'close_lid') as s:
        # Use the return path to close the lid precisely.
        if res_open is not None:
            res_close, why_close = move_along(r, res_open.back)
            if res_close is None:
                if why_close != 'stuck':
                    s.note(close_error=why_close)
        else:
            # Fallback if it was already open: find knob and box and slide opposite to the knob's side.
            sc_final = see(r)
            knob_f = sc_final.find('knob')
            # Box could be a block or a tray.
            box_f = sc_final.find('block') or sc_final.find('tray')
            if knob_f and box_f:
                # Use block's u if possible, otherwise assume radial from base.
                u = box_f.box.u if hasattr(box_f, 'box') else radial(box_f.center)
                direction = -u if (knob_f.center - box_f.center) @ u > 0 else u
                move_along(r, along_track(knob_f, direction, 0.1, feature=knob_f))
        
        s.note(closed=True)

    return None

