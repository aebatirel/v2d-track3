from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Perception: Identify the knob, lid, box, and pedestal. 
       The box may be classified as a 'block' or a 'tray'.
    2. Open Lid: Determine the sliding direction by moving the knob away from 
       the box center along the box's long axis.
    3. Extract Block: Once open, find the small block inside the box and place it on the pedestal.
    4. Close Lid: Use the return path from the opening motion to close the lid.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        # The knob is the most distinctive part (round, small, dark grey).
        knob = sc.find('knob')
        if knob is None:
            # Fallback: look for a small round block.
            knob = sc.find('block', color='grey')
            if knob is None:
                return s.fail('perception')
        
        # The lid is the part the knob sits on.
        lid = knob.on
        if lid is None:
            # If not explicitly linked, the lid is likely a block near the knob.
            lid = sc.find('block', exclude=[knob], near=knob.center, within=0.05)
            if lid is None:
                return s.fail('perception')
        
        # The box can be seen as a 'tray' or a 'block'. 
        # It's the largest part remaining that isn't the lid or knob.
        box = sc.find('tray')
        if box is None:
            box = sc.find('block', exclude=[lid, knob])
        
        if box is None:
            return s.fail('perception')
        
        # The pedestal is the remaining block on the table.
        pedestal = sc.find('block', exclude=[box, lid, knob])
        if pedestal is None:
            return s.fail('perception')
        
        s.note(box=box.id, lid=lid.id, knob=knob.id, pedestal=pedestal.id)

    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # The lid slides out over the end that the knob is near.
        # Therefore, the opening direction is the unit vector from box center to knob,
        # projected onto the box's long axis.
        axis = box.axis
        v_to_knob = knob.center - box.center
        # Dot product determines which side of the axis the knob is on.
        dir_vec = axis if (v_to_knob @ axis) > 0 else -axis
        
        # Distance to open is max ~8.6cm. 0.1m is safe to reach the stop.
        path_open = along_track(knob, dir_vec, 0.1)
        res, why = move_along(r, path_open)
        if res is None:
            # If stuck, it's possible the perceived 'axis' is inverted or the part is 
            # actually the pedestal. We fail with the library's reason.
            return s.fail(why)
        
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    with step(r, 'get_block') as s:
        # Look again to see the block now that the lid is open.
        sc_open = see(r)
        # The block inside is a small block, not the box, lid, or pedestal.
        # We exclude all previously identified parts.
        block = sc_open.find('block', exclude=[box, lid, knob, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Goal: place the block upright on the pedestal.
        dest = place_on(pedestal, block)
        
        # Pick the block for the specific placement on the pedestal.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        # Place the block.
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block=block.id)

    with step(r, 'close_lid') as s:
        # To close the lid, we use the inverse path captured during the open motion.
        # res.back is the Path back to the starting position.
        res_close, why_close = move_along(r, res.back)
        if res_close is None:
            # Closing failure is recorded.
            return s.fail(why_close)
        
        s.note(moved_back_mm=1000 * res_close.moved)

    return None

