from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid of a box open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    """

    # Step 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The pedestal is a block on the table, distinct from the box.
        # We find the smaller block (box is ~11cm, pedestal is ~3.5cm).
        blocks = sc.all(kind='block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Box is the largest block; pedestal is the smaller one.
        box = max(blocks, key=lambda p: p.length)
        pedestal = min(blocks, key=lambda p: p.length)
        
        # Store initial knob center to close it later.
        orig_knob_center = np.array(knob.center)
        z_knob_ref = knob.top

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Determine slide direction: the lid slides along the box's long axis.
        # The knob is located near the end that slides out.
        # The direction of the slide is the direction from box center to knob center.
        diff = np.array(knob.center) - np.array(box.center)
        dir_vec = box.axis if np.dot(diff, box.axis) > 0 else -box.axis
        
        # Slide distance: 7.8-8.6 cm. Use a safe middle value.
        open_xy = orig_knob_center + dir_vec * 0.082
        
        # Use a lower hover height to avoid joint limits (unreachable errors).
        # place_at default hover is z + 0.04.
        dest_open = place_at(open_xy, z=z_knob_ref, hover=z_knob_ref + 0.04)
        
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Find the block inside the box. It should be the smallest block now.
        blocks = sc.all(kind='block')
        # Exclude box and pedestal.
        candidates = [b for b in blocks if b.id != box.id and b.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        
        # The target block is the small square one.
        block = min(candidates, key=lambda p: p.length)
        
        # Destination is the center of the pedestal.
        dest_block = place_on(pedestal, block)
        
        # Pick the block. Use at='top' to ensure the gripper clears the box walls.
        held, why = pick_for(r, block, dest_block, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again (it has moved).
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Destination is the original closed position.
        dest_closed = place_at(orig_knob_center, z=z_knob_ref, hover=z_knob_ref + 0.04)
        
        held, why = pick_for(r, knob, dest_closed)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None
