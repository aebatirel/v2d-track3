from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Plan:
    1. Find the box, the knob of the lid, and the pedestal.
    2. Slide the lid open using the knob along the box's axis.
    3. Find the block now visible inside the box.
    4. Pick the block and place it on the pedestal.
    5. Slide the lid closed.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        # The box is the largest block in the scene.
        box = sc.find('block')
        # The knob is a specific kind of part.
        knob = sc.find('knob')
        if box is None or knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob is sitting on.
        lid = knob.on
        if lid is None:
            # Fallback: if knob.on is not set, look for the block that fits the lid's size.
            # Lid is similar in size to the box but thinner.
            lid = sc.find('block', exclude=[box])
            if lid is None:
                return s.fail('perception')
        
        # The pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box, lid])
        if pedestal is None:
            return s.fail('perception')
        
        s.note(box=box.id, lid=lid.id, knob=knob.id, pedestal=pedestal.id)

    with step(r, 'open_lid') as s:
        # The lid slides along the long axis of the box.
        # The knob is near the end that slides out.
        # Direction is along box.axis, positive if the knob is in that direction from center.
        axis = box.axis
        dir_vec = axis if (knob.center - box.center) @ axis > 0 else -axis
        
        # Define a track for the knob to slide. 0.1m is enough to fully open (max 8.6cm).
        path_open = along_track(knob, dir_vec, 0.1)
        res, why = move_along(r, path_open)
        if res is None:
            return s.fail(why)
        
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    with step(r, 'get_block') as s:
        # Look again to find the block now that the lid is open.
        sc = see(r)
        # The block is the smallest block remaining in the scene.
        block = sc.find('block', exclude=[box, lid, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Goal: place the block on the pedestal.
        dest = place_on(pedestal, block)
        
        # Pick the block specifically for this placement.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block=block.id)

    with step(r, 'close_lid') as s:
        # Close the lid using the inverse path provided by move_along.
        res_close, why_close = move_along(r, res.back)
        if res_close is None:
            return s.fail(why_close)
        
        s.note(moved_back_mm=1000 * res_close.moved)

    return None

