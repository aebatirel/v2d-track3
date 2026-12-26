from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Identify the knob, the box/lid assembly, and the pedestal.
       In the initial look, the box and lid are usually perceived as one block.
    2. Open Lid: Slide the lid open by the knob. The opening direction is along 
       the box's long axis towards the knob.
    3. Extract Block: Once open, identify the small block inside the box and 
       place it on the pedestal.
    4. Close Lid: Use the return path from the opening motion to close the lid.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        # 1. Find the knob.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # 2. Find the box/lid assembly. It is the block the knob is on (or nearest to).
        box_lid = knob.on
        if box_lid is None:
            box_lid = sc.find('block', near=knob.center, within=0.05)
        
        if box_lid is None:
            return s.fail('perception')
        
        # 3. Find the pedestal. It is the other block in the scene.
        pedestal = sc.find('block', exclude=[box_lid])
        if pedestal is None:
            return s.fail('perception')
        
        s.note(box_lid=box_lid.id, knob=knob.id, pedestal=pedestal.id)

    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis. 
        # According to task, the lid slides out over the end the knob is near.
        axis = box_lid.axis
        v_to_knob = knob.center - box_lid.center
        # Projection of the vector to the knob onto the long axis.
        dir_vec = axis if (v_to_knob @ axis) > 0 else -axis
        
        # The lid slides out ~8cm. 0.1m is a safe distance to reach the end stop.
        path_open = along_track(knob, dir_vec, 0.1)
        res, why = move_along(r, path_open)
        if res is None:
            return s.fail(why)
        
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    with step(r, 'get_block') as s:
        # Look again to see the block inside the box.
        sc_open = see(r)
        
        # The block inside is a small square block. We exclude the pedestal 
        # and anything too large to be the target block (the box/lid parts).
        # The target block is ~2cm, the pedestal ~3.5cm, the box ~11cm.
        candidates = [p for p in sc_open.all('block', exclude=[pedestal]) if p.length < 0.06]
        if not candidates:
            # Fallback: just try to find a block that isn't the pedestal.
            block = sc_open.find('block', exclude=[pedestal], near=box_lid.center, within=0.1)
        else:
            # The target block is the largest among the small candidates.
            block = max(candidates, key=lambda p: p.length)
            
        if block is None:
            return s.fail('perception')
        
        # Goal: place the block upright on the pedestal.
        # place_on centers the part on the pedestal's center.
        dest = place_on(pedestal, block)
        
        # Pick the block.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block=block.id)

    with step(r, 'close_lid') as s:
        # Use the cached return path to close the lid.
        res_close, why_close = move_along(r, res.back)
        if res_close is None:
            return s.fail(why_close)
        
        s.note(moved_back_mm=1000 * res_close.moved)

    return None

