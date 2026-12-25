from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Slide the lid open by its knob.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the lid, and the lid is part of the box structure.
        # In the simulation, they are often perceived as one block (the box).
        box = knob.on
        if box is None:
            # Fallback: find the largest block which is usually the box
            box = sc.find('block')
            if box is None:
                return s.fail('perception')
        
        # Pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')

        # Store the initial knob position to help with closing the lid later.
        initial_knob_center = np.array(knob.center)

    # The lid slides along the box's long axis.
    # The knob is near the end that slides out.
    # Use the box's axis to ensure the movement is aligned with the rails.
    if box.axis is None:
        # Fallback if axis is not determined
        diff = np.array(knob.center) - np.array(box.center)
        slide_dir = diff / np.linalg.norm(diff)
    else:
        # Determine if the knob is at the +axis or -axis end of the box.
        proj = np.dot(np.array(knob.center) - np.array(box.center), box.axis)
        slide_dir = box.axis * np.sign(proj)

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out approximately 8 cm.
        target_open = initial_knob_center + slide_dir * 0.08
        
        # Correcting the Z: The reference point for put is the underside.
        # The knob's underside is at the top of the box/lid structure.
        z_ref = box.top
        dest_open = place_at(target_open, z=z_ref)
        
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # 3. Pick the block from the box
    with step(r, 'pick_block') as s:
        # Look again to find the block now that the lid is open.
        sc = see(r)
        # The block is a small block near the box center, excluding the box and pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            # Try finding any other block that isn't the box or pedestal.
            block = sc.find('block', exclude=[box, pedestal])
            if block is None:
                return s.fail('perception')
        
        # Destination: centered on the pedestal.
        dest_ped = place_on(pedestal, block)
        
        held_b, why = pick_for(r, block, dest_ped)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        # Look again to find the knob in its open position.
        sc = see(r)
        knob_open = sc.find('knob')
        if knob_open is None:
            return s.fail('perception')
        
        # Move the knob back to the initial position.
        dest_closed = place_at(initial_knob_center, z=z_ref)
        
        held_k, why = pick_for(r, knob_open, dest_closed)
        if held_k is None:
            return s.fail(why)
        
        why = put(r, held_k, dest_closed)
        if why:
            return s.fail(why)

    # Final verification.
    with step(r, 'verify') as s:
        check_in(r, 'block', place_on(pedestal, None))
        
    return None
