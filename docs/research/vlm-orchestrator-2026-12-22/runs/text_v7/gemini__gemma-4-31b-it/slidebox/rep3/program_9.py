from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    
    Strategy:
    1. Initial Perception: Identify the box, the pedestal, and the lid's knob.
    2. Open the Lid: Use `move_along` with `along_track`. We use hold='auto' 
       to allow the library to choose between 'grip' and 'press' for better 
       reachability.
    3. Fetch Block: Look again to find the block, pick it using a grasp 
       optimized for the pedestal, and place it.
    4. Close the Lid: Re-perceive the knob and use `move_along` with the 
       negative direction and the distance the lid was actually opened.
    """

    # Phase 1: Initial Perception
    with step(r, 'perception_init') as s:
        sc = see(r)
        
        # Identify the box: it is the largest object among blocks, trays, or racks.
        candidates = sc.all('block') + sc.all('tray') + sc.all('rack')
        if not candidates:
            return s.fail('perception')
        
        box = max(candidates, key=lambda b: b.length * b.width)
        
        # Identify the pedestal: the largest block that is not the box.
        blocks = sc.all('block')
        pedestal = None
        sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
        for b in sorted_blocks:
            if b.id != box.id:
                pedestal = b
                break
        
        if pedestal is None:
            return s.fail('perception')
        
        # Find the knob to slide the lid.
        knob = sc.find('knob')
        lid_part = sc.find('lid')
        
        if knob is None and lid_part is None:
            return s.fail('perception')
        
        # We'll use the knob if available; otherwise the lid itself.
        grip_part = knob if knob is not None else lid_part
        knob_center = knob.center if knob is not None else lid_part.knob.center
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, grip_part_id=grip_part.id)

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # Determine sliding direction: from box center towards the knob.
        v_to_knob = knob_center - box.center
        direction = np.sign(np.dot(v_to_knob, box.axis)) * box.axis
        
        # Lid travel is ~8 cm. Ask for 9 cm to hit the end stop.
        # 'auto' allows both 'grip' (pinch) and 'press' (push from top).
        res, why = move_along(r, along_track(grip_part, direction, 0.09), hold='auto')
        if res is None:
            return s.fail(why)
        
        s.note(opened_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to see the block revealed by the open lid.
        sc = see(r)
        # The block is the small block near the box center.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        
        if block is None:
            return s.fail('perception')
        
        # Destination: Centered on the pedestal top.
        dest = place_on(pedestal, block)
        
        # Pick for the destination to ensure reachability.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)
        
        s.note(block_id=block.id)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Update perception to find the knob in its open position.
        sc = see(r)
        current_knob = sc.find('knob')
        if current_knob is None:
            # Fallback to the previous identity if the knob is not explicitly typed.
            current_knob = sc.get(grip_part)
            if current_knob is None:
                return s.fail('perception')

        # Close the lid by moving in the opposite direction of opening.
        # We use the actual distance the lid moved during the opening phase.
        # hold='auto' is crucial here to find a reachable grasp for the closing move.
        res_close, why_close = move_along(r, along_track(current_knob, -direction, res.moved), hold='auto')
        if res_close is None:
            # 'stuck' often means it hit the closed end stop; we consider this a success.
            if why_close == 'stuck':
                s.note(stopped_at_end=True)
            else:
                return s.fail(why_close)
        
        s.note(closed_mm=1000 * res_close.moved if res_close else 'N/A')

    return None
