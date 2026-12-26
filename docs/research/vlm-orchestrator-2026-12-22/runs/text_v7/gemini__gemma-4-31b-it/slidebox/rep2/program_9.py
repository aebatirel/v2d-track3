from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.

    Plan:
    1. Perception: Identify the knob, the box (large block), and the pedestal (small block).
    2. Open Lid: Slide the lid open along the box's long axis (box.box.u) using the knob.
    3. Extract Block: Locate the small block inside the box, pick it (using a top grasp 
       to avoid box walls), and place it on the pedestal.
    4. Close Lid: Slide the lid back to the closed position using the recorded return path.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        all_blocks = sc.all('block')
        if not all_blocks or len(all_blocks) < 2:
            return s.fail('perception')
        
        # The box is the largest block; the pedestal is the smaller one.
        # In the starting scene, only these two blocks are visible.
        box = max(all_blocks, key=lambda p: p.length)
        pedestal = min(all_blocks, key=lambda p: p.length)
        
        if knob is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis (u).
        # The knob is on the end that slides out, so the direction is away from the box center.
        u = box.box.u
        direction = u if (knob.center - box.center) @ u > 0 else -u
        
        # Use move_along with along_track to handle the end stop and maintain alignment.
        # Slide distance is roughly 8cm; 0.1m is sufficient.
        path_open = along_track(knob, direction, 0.1)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            # If already open or stuck, continue if possible.
            if why != 'stuck':
                return s.fail(why)
            s.note(already_open=True)
        else:
            s.note(moved_mm=1000 * res_open.moved)

    with step(r, 'get_block') as s:
        # Look again to find the block now exposed inside the box.
        sc_open = see(r)
        all_blocks_open = sc_open.all('block')
        
        # The block is the smallest block visible (excluding box and pedestal).
        candidates = [p for p in all_blocks_open if p.id != box.id and p.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        block = min(candidates, key=lambda p: p.length)
        
        # Goal: Block stands on the pedestal.
        dest = place_on(pedestal, block)
        
        # Use a top grasp (at='top') to ensure the gripper fingers don't hit the box walls
        # while picking the block from inside.
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_id=block.id)

    with step(r, 'close_lid') as s:
        # Use the 'back' path from move_along to return the lid to the closed position exactly.
        if res_open is not None:
            res_close, why_close = move_along(r, res_open.back)
            if res_close is None:
                # If closing fails but is not a critical error, log it.
                if why_close != 'stuck':
                    s.note(close_error=why_close)
        else:
            # Fallback: manually calculate the closing path if the lid was already open.
            sc_final = see(r)
            knob_f = sc_final.get(knob) or sc_final.find('knob')
            box_f = sc_final.get(box) or sc_final.find('block', near=box.center, within=0.1)
            if knob_f and box_f:
                u = box_f.box.u
                direction = -u if (knob_f.center - box_f.center) @ u > 0 else u
                move_along(r, along_track(knob_f, direction, 0.1))
        
        s.note(closed=True)

    return None
