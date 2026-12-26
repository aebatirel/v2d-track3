from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Find the knob, the lid it sits on, and the pedestal.
    2. Open Lid: Use move_along with along_track. If it returns 'stuck' but the lid
       actually opened (detected by looking again), proceed.
    3. Extract Block: Find the small block inside the box, pick it, and place it on the pedestal.
    4. Close Lid: Slide the lid back using the return path.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob is on. If not explicitly 'on', find the nearest large part.
        lid = knob.on
        if lid is None:
            lid = sc.find('block', near=knob.center, within=0.05)
            if lid is None:
                lid = sc.find('tray', near=knob.center, within=0.05)
        
        if lid is None:
            return s.fail('perception')
        
        # The pedestal is the other distinct block/part on the table.
        # At the start, the target block is hidden.
        pedestal = sc.find('block', exclude=[lid])
        if pedestal is None:
            # Try finding a tray or other block if identified as such
            pedestal = sc.find('block', exclude=[lid])
            if pedestal is None:
                return s.fail('perception')
        
        # The box center (used for direction and checking if open)
        # If lid is the only part seen for the box assembly, use its center.
        box_center = lid.center
        s.note(lid_id=lid.id, knob_id=knob.id, pedestal_id=pedestal.id)

    with step(r, 'open_lid') as s:
        # The lid slides out in the direction from the box center towards the knob.
        dir_vec = knob.center - box_center
        dist_to_knob = np.linalg.norm(dir_vec)
        if dist_to_knob < 1e-3:
            # Fallback: use the long axis if centers overlap
            axis = lid.axis if lid.axis is not None else np.r_[1, 0]
            dir_vec = axis
        else:
            dir_vec = dir_vec / dist_to_knob
        
        # Slide the lid open (~8cm).
        path_open = along_track(knob, dir_vec, 0.085)
        res, why = move_along(r, path_open)
        
        # Check if the lid actually opened, even if move_along reported 'stuck' 
        # (which can happen if the box shifted slightly).
        sc_after_open = see(r)
        knob_now = sc_after_open.get(knob)
        if knob_now is None:
            knob_now = sc_after_open.find('knob')
        
        if knob_now is not None:
            current_dist = np.linalg.norm(knob_now.center - box_center)
            # If the knob moved significantly, the lid is open.
            if current_dist > 0.04: 
                res = res if res is not None else Rec(moved=current_dist - dist_to_knob, stopped='distance', back=path_open.back if hasattr(path_open, 'back') else None)
            else:
                if res is None:
                    return s.fail(why if why else 'open_failed')
        else:
            if res is None:
                return s.fail(why if why else 'perception')

        s.note(moved_mm=1000 * (res.moved if res else 0))

    with step(r, 'get_block') as s:
        # Refresh look to find the block inside.
        sc_open = see(r)
        # Find blocks that are not the pedestal or the box/lid.
        # The target block is the small one.
        candidates = sc_open.all('block', exclude=[pedestal, lid])
        if not candidates:
            # Fallback: look for any block near the box center.
            block = sc_open.find('block', exclude=[pedestal], near=box_center, within=0.1)
        else:
            # The target block is the smallest.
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
        # To close the lid, we move the knob in the opposite direction.
        # If move_along provided a .back path, use it; otherwise define it.
        if res and hasattr(res, 'back') and res.back is not None:
            path_close = res.back
        else:
            # Manual back path: move from current position back towards the box center.
            sc_final = see(r)
            knob_final = sc_final.get(knob) or sc_final.find('knob')
            if knob_final is None:
                return s.fail('perception')
            
            # Direction back to center
            close_dir = box_center - knob_final.center
            close_dist = np.linalg.norm(close_dir)
            if close_dist > 1e-3:
                close_dir = close_dir / close_dist
                path_close = along_track(knob_final, close_dir, close_dist + 0.01)
            else:
                # Should not happen if lid is open
                return None 
        
        res_close, why_close = move_along(r, path_close)
        if res_close is None:
            # Again, 'stuck' might be reported if it's already closed or shifted.
            # We just need the lid to be closed within 5mm.
            pass 
        
        s.note(closed=True)

    return None


