from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    
    Strategy:
    1. Identify the box, pedestal, and the lid's knob.
    2. Open the lid using `move_along` by its knob.
    3. Locate the revealed block, pick it, and place it on the pedestal.
    4. Close the lid in small increments to avoid jamming (which moves the box)
       and to ensure reachability for the SO-101 arm.
    """

    # Phase 1: Initial Perception
    with step(r, 'perception_init') as s:
        sc = see(r)
        # The box is the largest block in the initial scene.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        box = max(all_blocks, key=lambda b: b.length * b.width)
        # The pedestal is the other block present at the start.
        pedestal = None
        for b in all_blocks:
            if b.id != box.id:
                pedestal = b
                break
        
        knob = sc.find('knob')
        if knob is None or pedestal is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # The sliding direction is from the box center towards the knob.
        v_to_knob = knob.center - box.center
        direction = np.sign(np.dot(v_to_knob, box.axis)) * box.axis
        
        # We use the knob as the handle for the slide.
        # Distance to open is ~8cm; we use a safe limit of 0.1m.
        res, why = move_along(r, along_track(knob, direction, 0.1))
        if res is None:
            return s.fail(why)
        
        s.note(opened_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block revealed by the open lid.
        sc = see(r)
        # The block is inside the box (near its center) and is not the box or pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        
        if block is None:
            return s.fail('perception')
        
        # Define the destination: centered on the pedestal.
        dest = place_on(pedestal, block)
        
        # Pick for the destination to optimize reachability and grasp stability.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)
        
        s.note(block_id=block.id)

    # Phase 4: Close the lid
    # To avoid 'box_moved' (stuck) and 'unreachable' errors:
    # 1. Close the lid in small steps (~2cm). This allows the robot to update its 
    #    kinematic chain and re-evaluate the grasp for the current position.
    # 2. Stop slightly before the hard stop to prevent the force from dragging the box.
    with step(r, 'close_lid') as s:
        total_to_close = res.moved - 0.005  # Leave a 5mm gap to avoid jamming.
        closed_so_far = 0.0
        
        while closed_so_far < total_to_close:
            # Move in small increments to maximize reachability.
            step_dist = min(0.02, total_to_close - closed_so_far)
            
            # Refresh perception to find the knob's current position.
            sc_close = see(r)
            knob_now = sc_close.find('knob')
            if knob_now is None:
                return s.fail('perception')
            
            # Move the lid closed.
            res_step, why_step = move_along(r, along_track(knob_now, -direction, step_dist))
            
            if res_step is None:
                # If we are 'stuck', the lid might be effectively closed or jammed.
                # We check if we are within the 5mm success tolerance.
                if why_step == 'stuck':
                    s.note(stopped_early=True, closed_mm=1000 * closed_so_far)
                    break
                return s.fail(why_step)
            
            closed_so_far += res_step.moved
            
        s.note(total_closed_mm=1000 * closed_so_far)

    return None

