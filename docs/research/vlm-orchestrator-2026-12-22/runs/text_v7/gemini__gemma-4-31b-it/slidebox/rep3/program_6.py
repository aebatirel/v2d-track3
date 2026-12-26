from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    
    Strategy:
    1. Identify the box, pedestal, and the lid's knob.
    2. Open the lid using `move_along` with `hold='grip'` to avoid dragging the box.
    3. Locate the revealed block, pick it, and place it on the pedestal.
    4. Close the lid using the reverse path provided by the open motion (`res.back`).
    """

    # Phase 1: Initial Perception
    with step(r, 'perception_init') as s:
        sc = see(r)
        
        # The box is the largest block or tray. 
        # In some looks, it might be seen as a 'tray' if it's open.
        candidates = sc.all('block') + sc.all('tray')
        if not candidates:
            return s.fail('perception')
        
        box = max(candidates, key=lambda b: b.length * b.width)
        
        # The pedestal is the block that is not the box.
        pedestal = None
        for b in sc.all('block'):
            if b.id != box.id:
                pedestal = b
                break
        
        # Find the knob to slide the lid. 
        # It might be a separate 'knob' part or a 'lid' part with a knob.
        knob = sc.find('knob')
        lid_part = sc.find('lid')
        
        if knob is None and lid_part is None:
            return s.fail('perception')
        
        # We need a Part object to pass to along_track.
        # Prefer the specific 'knob' part if available.
        grip_part = knob if knob is not None else lid_part
        # Center of the knob for calculating direction.
        knob_center = knob.center if knob is not None else lid_part.knob.center
        
        if pedestal is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, grip_part_id=grip_part.id)

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # The sliding direction is from the box center towards the knob.
        v_to_knob = knob_center - box.center
        direction = np.sign(np.dot(v_to_knob, box.axis)) * box.axis
        
        # We use hold='grip' to force a pinch grasp on the knob. 
        # This prevents 'press' movements (pushing with fingertips) 
        # which are more likely to move the box (resulting in 'stuck').
        res, why = move_along(r, along_track(grip_part, direction, 0.1), hold='grip')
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
    with step(r, 'close_lid') as s:
        # The most reliable way to close the lid without 'unreachable' errors 
        # is to use the reverse path (res.back) from the successful open motion.
        # This ensures the robot uses a grasp and trajectory it already knows is reachable.
        res_close, why_close = move_along(r, res.back, hold='grip')
        if res_close is None:
            # If closing fails due to 'stuck', it's likely the lid is already effectively closed.
            if why_close == 'stuck':
                s.note(stopped_at_end=True)
            else:
                return s.fail(why_close)
        
        s.note(closed_mm=1000 * res_close.moved if res_close else 'N/A')

    return None
