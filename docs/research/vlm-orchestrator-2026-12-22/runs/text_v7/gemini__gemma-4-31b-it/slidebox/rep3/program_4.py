from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    
    Strategy:
    1. Identify the box, pedestal, and the lid's knob.
    2. Determine the sliding direction of the lid (along the box's long axis, 
       towards the knob).
    3. Open the lid using `move_along`.
    4. Locate the block revealed inside the box.
    5. Pick the block and place it on the pedestal.
    6. Close the lid. To avoid 'unreachable' errors seen in long motions,
       we close the lid in two smaller increments.
    """

    # Phase 1: Perception - Find the box, pedestal, and knob
    with step(r, 'perception_init') as s:
        sc = see(r)
        all_blocks = sc.all('block')
        knob = sc.find('knob')
        
        if len(all_blocks) < 2 or knob is None:
            return s.fail('perception')
        
        # Box is the largest block (~11x9 cm), pedestal is the smallest (~3.5x3.5 cm)
        sorted_blocks = sorted(all_blocks, key=lambda b: b.length * b.width)
        pedestal = sorted_blocks[0]
        box = sorted_blocks[-1]
        
        # The lid is identified by the library's 'lid' kind.
        lid = sc.find('lid')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # Direction is from box center towards the knob.
        v_to_knob = knob.center - box.center
        direction = np.sign(np.dot(v_to_knob, box.axis)) * box.axis
        
        # Use lid if found, otherwise use the knob as the handle.
        move_part = lid if lid is not None else knob
        
        # Distance to open is ~8 cm. 0.09 is a safe limit; move_along stops at the end stop.
        res, why = move_along(r, along_track(move_part, direction, 0.09))
        if res is None:
            return s.fail(why)
        
        s.note(opened_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block revealed by the open lid.
        sc = see(r)
        # The block is inside the box (near center) and is not the box or pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        
        if block is None:
            return s.fail('perception')
        
        # Define the destination on the pedestal.
        dest = place_on(pedestal, block)
        
        # Pick for the destination to optimize reachability.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)
        
        s.note(block_id=block.id)

    # Phase 4: Close the lid
    # To resolve 'unreachable' issues encountered when pushing the lid fully closed
    # in one motion, we split the closing process into two smaller steps.
    with step(r, 'close_lid') as s:
        dist_to_close = res.moved
        # We must re-identify the lid/knob as the scene state has changed.
        sc_close = see(r)
        move_part_close = sc_close.get(move_part) or sc_close.find('knob')
        if move_part_close is None:
            return s.fail('perception')
        
        # First half of the closing motion
        res1, why1 = move_along(r, along_track(move_part_close, -direction, dist_to_close * 0.5))
        if res1 is None:
            # If half the distance is unreachable, the whole motion likely is.
            return s.fail(why1)
        
        # Second half of the closing motion
        # Look again to update the current position of the lid.
        sc_close2 = see(r)
        move_part_close2 = sc_close2.get(move_part_close) or sc_close2.find('knob')
        if move_part_close2 is None:
            return s.fail('perception')
            
        res2, why2 = move_along(r, along_track(move_part_close2, -direction, dist_to_close * 0.5))
        if res2 is None:
            return s.fail(why2)
        
        s.note(closed_mm=1000 * (res1.moved + res2.moved))

    return None
