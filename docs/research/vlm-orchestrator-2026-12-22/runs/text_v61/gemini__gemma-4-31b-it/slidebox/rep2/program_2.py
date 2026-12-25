from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Slide the lid open by its knob.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    
    Crucially, based on trace analysis, the lid is likely merged with the box 
    perception-wise (both are the same height and color). The knob is a 
    separate part on top. We slide the lid by grasping and moving the knob.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is merged with the box, so knob.on is the box
        box = knob.on
        if box is None:
            # Fallback: the largest block is usually the box
            box = sc.find('block')
            if box is None:
                return s.fail('perception')
        
        # Pedestal is the other block
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')

    # Calculate the sliding direction
    # The lid slides along the box's long side. 
    # The knob is near the end that slides out.
    # The direction from the box center to the knob center is the sliding direction.
    diff = np.array(knob.center) - np.array(box.center)
    slide_dir = diff / np.linalg.norm(diff)

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out approx 8cm. 
        # We move the knob in the slide_dir.
        target_open = np.array(knob.center) + slide_dir * 0.08
        # We use place_at with z=knob.top to treat the knob's top as the reference
        # and avoid pushing it down into the lid.
        dest_open = place_at(target_open, z=knob.top)
        
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # 3. Pick the block from the box
    with step(r, 'pick_block') as s:
        sc = see(r)
        # Now that the lid is open, find the small block inside the box.
        # Exclude the box itself and the pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Destination: on the pedestal.
        dest_ped = place_on(pedestal, block)
        
        held_b, why = pick_for(r, block, dest_ped)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Move the knob back in the opposite direction.
        # Calculate the distance to go back (approx 8cm).
        target_closed = np.array(knob.center) - slide_dir * 0.08
        dest_closed = place_at(target_closed, z=knob.top)
        
        held_k, why = pick_for(r, knob, dest_closed)
        if held_k is None:
            return s.fail(why)
        
        why = put(r, held_k, dest_closed)
        if why:
            return s.fail(why)

    # Final check to see if the block reached the pedestal
    with step(r, 'verify') as s:
        check_in(r, 'block', place_on(pedestal, None))
        
    return None
