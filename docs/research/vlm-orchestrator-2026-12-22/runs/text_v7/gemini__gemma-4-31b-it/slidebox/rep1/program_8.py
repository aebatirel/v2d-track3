from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block and place it on the pedestal.
    3. Slide the lid closed again, without dragging the box.
    """

    # Phase 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        lid = sc.find('lid')
        
        # The part used to slide the lid
        slide_part = knob if knob else lid
        if slide_part is None:
            return s.fail('perception')
        
        # Identify the box (the object the lid/knob is on)
        box = None
        if knob:
            box = sc.get(knob.on)
        elif lid:
            box = sc.get(lid.on)
            
        if box is None:
            # Fallback: the box is likely the largest tray or block
            containers = sc.all('tray') + sc.all('block')
            if not containers:
                return s.fail('perception')
            containers.sort(key=lambda c: c.length * c.width, reverse=True)
            box = containers[0]
            
        # The pedestal is a block that is not the box
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, slide_part_id=slide_part.id)

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # Find the direction to slide: from box center towards the knob's center
        knob_center = knob.center if knob else lid.knob.center
        u_vec = knob_center - box.center
        
        # The lid slides along the box's long axis.
        # Ensure direction is aligned with the box axis.
        direction = box.axis if np.dot(u_vec, box.axis) > 0 else -box.axis
        
        # Specify the feature to grasp (the knob)
        feature = knob if knob else lid.knob
        
        # Slide the lid open. 8.5cm covers the target range.
        res_open, why = move_along(r, along_track(slide_part, direction, 0.085, feature=feature))
        if res_open is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res_open.moved, stopped=res_open.stopped)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        # Look again to find the block inside the opened box.
        sc = see(r)
        # The block is the one near the box center, not the box or pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            # Fallback: identify the small block among remaining blocks.
            remaining = sc.all('block', exclude=[box, pedestal])
            if not remaining:
                return s.fail('perception')
            remaining.sort(key=lambda b: b.length * b.width)
            block = remaining[0]
        
        # Goal: place the block on the pedestal.
        dest = place_on(pedestal, block)
        
        # Grasp the block at its middle.
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal. 
        # Use compliant descent and relax the gripper to avoid shifting the pedestal.
        why = put(r, held, dest, descent_speed=0.01, compliant=True, relax=True)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    with step(r, 'close_lid') as s:
        # Use the path back provided by the opening action.
        # This is the most reliable way to reverse the motion.
        # We try hold='auto' first as it is generally more reachable than 'press'.
        res_close, why = move_along(r, res_open.back, hold='auto')
        
        if res_close is None:
            # If 'auto' fails, try 'press' as a fallback.
            res_close, why_press = move_along(r, res_open.back, hold='press')
            if res_close is None:
                s.note(reason='close_failed', detail=why_press)
                return s.fail(why_press)
                
        s.note(closed_mm=1000 * res_close.moved)

    return None

