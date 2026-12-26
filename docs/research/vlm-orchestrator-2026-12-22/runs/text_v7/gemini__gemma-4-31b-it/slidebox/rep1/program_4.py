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
        
        # The knob is on the lid; since the lid is flush, knob.on is usually the box.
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
        # We use along_track with the knob as the part to be grasped.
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
        dest = place_on(pedestal, block)
        
        # Pick the block using a grasp compatible with the destination.
        # Since the block is inside the box, the library handles the approach.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    # Move the lid back to its original position.
    with step(r, 'close_lid') as s:
        # res.back from the opening move_along call is the correct path to close the lid.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(closed_mm=1000 * res_close.moved)

    return None
