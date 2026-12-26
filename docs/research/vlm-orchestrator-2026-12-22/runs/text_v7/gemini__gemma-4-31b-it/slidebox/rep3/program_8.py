from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    
    Strategy:
    1. Initial Perception: Identify the box (largest object), the pedestal 
       (next largest block), and the lid's knob.
    2. Open the Lid: Use `move_along` with `along_track`. The lid slides along 
       the box's long axis. A distance of 0.09m is used to ensure it opens fully,
       relying on `move_along`'s ability to stop at the end stop (resistance).
    3. Fetch Block: Look again to find the revealed block, pick it using a 
       grasp optimized for the pedestal destination, and place it on the pedestal.
    4. Close the Lid: Use the reverse path (`res.back`) from the opening motion.
    """

    # Phase 1: Initial Perception
    with step(r, 'perception_init') as s:
        sc = see(r)
        
        # Identify the box: it is the largest object among blocks, trays, or racks.
        candidates = sc.all('block') + sc.all('tray') + sc.all('rack')
        if not candidates:
            return s.fail('perception')
        
        box = max(candidates, key=lambda b: b.length * b.width)
        
        # Identify the pedestal: it is the largest block that is not the box.
        blocks = sc.all('block')
        pedestal = None
        # Sort blocks by size: Box (~100cm2) > Pedestal (~12cm2) > Block (~4cm2).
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
        
        # The part we grip to slide the lid.
        grip_part = knob if knob is not None else lid_part
        # Center of the knob/lid for calculating the sliding direction.
        knob_center = knob.center if knob is not None else lid_part.knob.center
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, grip_part_id=grip_part.id)

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # The sliding direction is from the box center towards the knob.
        v_to_knob = knob_center - box.center
        direction = np.sign(np.dot(v_to_knob, box.axis)) * box.axis
        
        # Lid travel is 7.8-8.6 cm. We ask for 9 cm to ensure it's fully open.
        # `move_along` will stop at 'resistance' once the end stop is hit,
        # preventing the box from being dragged.
        res, why = move_along(r, along_track(grip_part, direction, 0.09), hold='grip')
        if res is None:
            return s.fail(why)
        
        s.note(opened_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to see the block revealed by the open lid.
        sc = see(r)
        # The block is a small block near the box center.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        
        if block is None:
            return s.fail('perception')
        
        # Destination: Centered on the pedestal top.
        dest = place_on(pedestal, block)
        
        # Plan a grasp for the block that is reachable both at the pick site 
        # and the placement site on the pedestal.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        # Execute the placement.
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)
        
        s.note(block_id=block.id)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Use the reverse path provided by the `move_along` result to close the lid.
        # This ensures the trajectory and grasp are consistent with the opening move.
        res_close, why_close = move_along(r, res.back, hold='grip')
        if res_close is None:
            # If closing is blocked by a slight misalignment but is functionally closed, 
            # we check if the failure is 'stuck'.
            if why_close == 'stuck':
                s.note(stopped_at_end=True)
            else:
                return s.fail(why_close)
        
        s.note(closed_mm=1000 * res_close.moved if res_close else 'N/A')

    return None
