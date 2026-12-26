from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block and place it on the pedestal.
    3. Slide the lid closed again.
    """

    # Phase 1: Initial Perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is likely not seen as a separate 'lid' part because it's flush.
        # The knob is attached to the lid, and the lid is part of the box.
        # According to the trace, knob.on is the box.
        box = sc.get(knob.on)
        if box is None or box.kind != 'block':
            # Fallback: search for the largest block
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            box = blocks[0]
            
        # The pedestal is the other block (smaller than the box).
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis. 
        # It slides out over the end where the knob is located.
        # The direction of sliding is from the box center towards the knob's side.
        u_vec = knob.center - box.center
        direction = box.axis if np.dot(u_vec, box.axis) > 0 else -box.axis
        
        # Distance is 7.8-8.6 cm. Using 0.085 m as a target.
        # The 'part' for along_track can be the knob itself.
        res, why = move_along(r, along_track(knob, direction, 0.085, feature=knob))
        if res is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        # Look again to see the block revealed inside the box.
        sc = see(r)
        # The block is the small block near the box center.
        # We exclude the box and the pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            # Try to find any block that isn't the box or pedestal
            blocks = sc.all('block', exclude=[box, pedestal])
            if not blocks:
                return s.fail('perception')
            block = blocks[0]
        
        # Goal: Block stands on the pedestal.
        # place_on creates a Place target on the pedestal's top.
        dest = place_on(pedestal, block)
        
        # Pick the block using a grasp compatible with the destination.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    with step(r, 'close_lid') as s:
        # Use the 'back' path provided by the opening motion to slide the lid shut.
        # res is the result from the opening move_along call.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(closed_mm=1000 * res_close.moved)

    return None
