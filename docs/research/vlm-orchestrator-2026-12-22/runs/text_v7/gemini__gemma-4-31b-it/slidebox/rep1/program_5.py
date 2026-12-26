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
    # Identify the knob, the box it's attached to, and the pedestal.
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the lid; the lid is flush with the box.
        box = sc.get(knob.on)
        if box is None or box.kind != 'block':
            # Fallback: the box is the largest block in the scene.
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            box = blocks[0]
            
        # The pedestal is a block that is not the box.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # Phase 2: Open the Lid
    # The lid slides along the box's long axis, moving out the end near the knob.
    with step(r, 'open_lid') as s:
        # Calculate the direction from box center towards the knob.
        # The slide is constrained to the box's long axis (box.axis).
        u_vec = knob.center - box.center
        direction = box.axis if np.dot(u_vec, box.axis) > 0 else -box.axis
        
        # Slide distance is roughly 8 cm (7.8-8.6 cm). 
        res, why = move_along(r, along_track(knob, direction, 0.085))
        if res is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the Block
    # Once open, the block inside becomes visible.
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Look for the block (small block) near the box's center.
        # It is not the box and not the pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            # Try to find any remaining block that fits the description.
            blocks = sc.all('block', exclude=[box, pedestal])
            if not blocks:
                return s.fail('perception')
            # Pick the smallest one as the block is the smallest block in the scene.
            blocks.sort(key=lambda b: b.length * b.width)
            block = blocks[0]
        
        # Place the block on top of the pedestal.
        # We use a slow descent speed and compliant put to prevent the block from tipping.
        dest = place_on(pedestal, block)
        
        # Pick the block. 'at=mid' usually provides a more stable grasp for small blocks.
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal with care.
        why = put(r, held, dest, descent_speed=0.01, compliant=True)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    # Move the lid back to its original position.
    # Some scenes may fail move_along(r, res.back) due to wrist kinematics throughout the path.
    # We attempt the full path first, and if it fails, we close the lid in two stages.
    with step(r, 'close_lid') as s:
        res_close, why_close = move_along(r, res.back)
        
        if res_close is None:
            s.note(reason='full_path_unreachable', detail=why_close)
            # Stage 1: Close halfway
            res_h1, why_h1 = move_along(r, along_track(knob, -direction, res.moved * 0.5))
            if res_h1 is None:
                return s.fail(why_h1)
            
            # Stage 2: Close the remaining distance
            remaining_dist = res.moved - res_h1.moved
            res_h2, why_h2 = move_along(r, along_track(res_h1.part, -direction, remaining_dist))
            if res_h2 is None:
                return s.fail(why_h2)
            
            res_close = res_h2
            
        s.note(closed_mm=1000 * res_close.moved)

    return None
