from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    
    Strategy:
    1. Identify the box (largest block), pedestal (smallest block), and the lid's knob.
    2. Determine the sliding direction of the lid (along the box's long axis, 
       towards the knob's side).
    3. Open the lid using `move_along` and `along_track`.
    4. Locate the block revealed inside the box.
    5. Pick the block and place it on the pedestal.
    6. Close the lid using the `res.back` path provided by the opening motion.
    """

    # Phase 1: Perception - Find the box, pedestal, and knob
    with step(r, 'perception_init') as s:
        sc = see(r)
        all_blocks = sc.all('block')
        knob = sc.find('knob')
        
        if len(all_blocks) < 2 or knob is None:
            return s.fail('perception')
        
        # Box is the largest block (~11x9 cm), pedestal is the smallest (~3.5x3.5 cm)
        # We use a simple area-based sort.
        sorted_blocks = sorted(all_blocks, key=lambda b: b.length * b.width)
        pedestal = sorted_blocks[0]
        box = sorted_blocks[-1]
        
        # The lid might be identified as a 'lid' part or just the surface the knob is on.
        lid = sc.find('lid')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # The sliding direction is towards the end where the knob is located.
        v_to_knob = knob.center - box.center
        # Project this vector onto the box's long axis to get the sliding unit vector.
        direction = np.sign(np.dot(v_to_knob, box.axis)) * box.axis
        
        # The part to move is either the 'lid' (if seen) or the 'knob' itself.
        # The library's along_track handles the appropriate grasp of the feature.
        move_part = lid if lid is not None else knob
        
        # Distance to open is 7.8-8.6 cm. 0.09 is a safe upper bound since 
        # move_along stops at the end stop (resistance).
        res, why = move_along(r, along_track(move_part, direction, 0.09))
        if res is None:
            return s.fail(why)
        
        s.note(opened_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the revealed block.
        sc = see(r)
        # The block is inside the box, so it's the one nearest the box's center
        # that isn't the box or the pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        
        if block is None:
            return s.fail('perception')
        
        # Define the destination on the pedestal. 
        # place_on centres the part on the base.
        dest = place_on(pedestal, block)
        
        # Pick for the target place to ensure reachability of the destination pose.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)
        
        s.note(block_id=block.id)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Use the recorded path back (from move_along's result) to close the lid.
        res_close, why_close = move_along(r, res.back)
        if res_close is None:
            return s.fail(why_close)
        
        s.note(closed_mm=1000 * res_close.moved)

    return None
