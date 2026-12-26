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
        lid = sc.find('lid')
        knob = sc.find('knob')
        
        # Identify the box and the pedestal from all blocks on the table.
        # Box: ~11x9 cm, Pedestal: ~3.5x3.5 cm, Internal block: ~2x2 cm (hidden).
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort by footprint size to distinguish box from pedestal.
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        box = blocks[0]
        pedestal = blocks[1]
        
        if lid is None or knob is None:
            return s.fail('perception')

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid slides along its long axis (lid.axis) towards the end where the knob is.
        # Determine the sliding direction vector u.
        u_vec = knob.center - lid.center
        direction = lid.axis if np.dot(u_vec, lid.axis) > 0 else -lid.axis
        
        # Distance is 7.8-8.6 cm. Use 0.085 m as a target.
        # move_along returns (res, why) or (None, why).
        res, why = move_along(r, along_track(lid, direction, 0.085, feature=knob))
        if res is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        # Look again to see the block now revealed inside the box.
        sc = see(r)
        # The internal block is the smallest block and is near the box's center.
        # It's not the box or the pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Goal: Block stands on the pedestal.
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
        res, why = move_along(r, res.back)
        if res is None:
            return s.fail(why)
        s.note(closed_mm=1000 * res.moved)

    return None

