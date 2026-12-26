from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Identify the knob, the box (large block/tray), and the pedestal (small block).
    2. Open Lid: Slide the lid open using the knob along the box's long axis.
    3. Extract Block: Identify the small block inside the now-open box and place it on the pedestal.
    4. Close Lid: Use the return path to slide the lid closed.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob is on.
        lid = knob.on
        if lid is None:
            # Fallback: find the part nearest to the knob that is a block/disc/etc.
            lid = sc.find('block', near=knob.center)
        
        # The box is the largest block that isn't the lid.
        all_blocks = sc.all('block')
        box_candidates = [p for p in all_blocks if p != lid]
        if not box_candidates:
            # Box might be seen as a tray if it's already slightly open or perceived as such
            box = sc.find('tray')
        else:
            box = max(box_candidates, key=lambda p: p.length)
            
        if box is None:
            return s.fail('perception')
            
        # Pedestal is the block that is not the box or lid.
        # We look for the one closest to the expected pedestal size (~3.5cm).
        pedestal_candidates = [p for p in all_blocks if p != box and p != lid]
        if not pedestal_candidates:
            return s.fail('perception')
        
        # Pedestal is the smallest block that isn't the target block (target block is inside, not seen yet).
        # At the start, only the pedestal and box/lid are visible.
        pedestal = min(pedestal_candidates, key=lambda p: p.length)
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis (u).
        # Use the box's box.u if available, otherwise the vector from center to knob.
        if hasattr(box, 'box') and box.box is not None:
            u = box.box.u
        else:
            u = (knob.center - box.center)
            u = u / np.linalg.norm(u)
            
        # The lid slides out over the end that the knob is near.
        # Direction should be from the box center towards the knob.
        direction = u if (knob.center - box.center) @ u > 0 else -u
        
        # Lid slides out 7.8-8.6 cm. 0.09m is a safe distance to hit the stop.
        # feature=None tells the library to treat the knob part as the grasp target.
        path_open = along_track(knob, direction, 0.09, feature=None)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            if why == 'stuck':
                s.note(already_open=True)
            else:
                return s.fail(why)
        else:
            s.note(moved_mm=1000 * res_open.moved)

    with step(r, 'get_block') as s:
        # Look again to find the block inside.
        sc_open = see(r)
        
        # Target block is the smallest block (~2cm). Pedestal is larger (~3.5cm).
        # Lid and Box are largest (~11cm).
        all_blocks_open = sc_open.all('block')
        if not all_blocks_open:
            return s.fail('perception')
            
        # Filter out the large parts.
        small_blocks = [p for p in all_blocks_open if p.length < 0.05]
        if not small_blocks:
            return s.fail('perception')
            
        # The target block is the smallest.
        block = min(small_blocks, key=lambda p: p.length)
        
        # Identify pedestal from the current look (it should still be the one we found).
        # Use the ID from the first look to be safe.
        pedestal_now = sc_open.get(pedestal.id)
        if pedestal_now is None:
            # Fallback: it's the block that is not the target block and not the lid.
            pedestal_now = max(small_blocks, key=lambda p: p.length)
            
        # Goal: Block stands on the pedestal.
        dest = place_on(pedestal_now, block)
        
        # Use at='top' to ensure we clear the walls of the box.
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
            # Fallback if the lid was already open.
            sc_final = see(r)
            knob_f = sc_final.find('knob')
            box_f = sc_final.find('block') or sc_final.find('tray')
            if knob_f and box_f:
                if hasattr(box_f, 'box') and box_f.box is not None:
                    u = box_f.box.u
                else:
                    u = (knob_f.center - box_f.center)
                    u = u / np.linalg.norm(u)
                
                # Slide opposite to the direction from center to knob.
                direction_close = -u if (knob_f.center - box_f.center) @ u > 0 else u
                move_along(r, along_track(knob_f, direction_close, 0.1, feature=None))
        
        s.note(closed=True)

    return None

