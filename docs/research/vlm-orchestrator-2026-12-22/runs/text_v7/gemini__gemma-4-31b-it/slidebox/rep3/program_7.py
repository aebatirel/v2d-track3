from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on the pedestal,
    and close the lid.
    
    Strategy:
    1. Identify the box (largest block/tray/rack), the pedestal (second largest block), 
       and the lid's knob.
    2. Open the lid using `move_along` with a conservative distance (0.08m) to 
       avoid dragging the box after the lid hits its end stop.
    3. Locate the revealed block, pick it, and place it on the pedestal.
    4. Close the lid using the reverse path provided by the open motion.
    """

    # Phase 1: Initial Perception
    with step(r, 'perception_init') as s:
        sc = see(r)
        
        # The box is the largest object among blocks, trays, or racks.
        candidates = sc.all('block') + sc.all('tray') + sc.all('rack')
        if not candidates:
            return s.fail('perception')
        
        box = max(candidates, key=lambda b: b.length * b.width)
        
        # The pedestal is the largest block that is not the box.
        # Block sizes: Block (~2cm) < Pedestal (~3.5cm) < Box (~11cm).
        blocks = sc.all('block')
        pedestal = None
        # Sort blocks by size to find the one that is likely the pedestal
        sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
        for b in sorted_blocks:
            if b.id != box.id:
                pedestal = b
                break
        
        # Find the knob to slide the lid.
        knob = sc.find('knob')
        lid_part = sc.find('lid')
        
        if knob is None and lid_part is None:
            return s.fail('perception')
        
        # We need a Part object to pass to along_track.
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
        
        # Use a conservative distance (0.08m). The lid opens between 7.8 and 8.6 cm.
        # Pulling too far (e.g., 0.1m) can drag the box, causing a 'stuck' error 
        # and violating the box-movement constraint.
        res, why = move_along(r, along_track(grip_part, direction, 0.08), hold='grip')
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
        # Use the reverse path (res.back) to ensure the robot uses a 
        # trajectory and grasp that are known to be reachable.
        res_close, why_close = move_along(r, res.back, hold='grip')
        if res_close is None:
            # If closing fails due to 'stuck', it might be already effectively closed.
            if why_close == 'stuck':
                s.note(stopped_at_end=True)
            else:
                return s.fail(why_close)
        
        s.note(closed_mm=1000 * res_close.moved if res_close else 'N/A')

    return None
