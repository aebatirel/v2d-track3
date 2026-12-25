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
        
        # The box and pedestal are the two main blocks visible at the start.
        blocks = sc.all(kind='block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Box is the largest block; pedestal is the smaller one.
        box = max(blocks, key=lambda p: p.length)
        pedestal = min(blocks, key=lambda p: p.length)
        
        # Store the initial position of the knob to close it later.
        orig_knob_center = np.array(knob.center)
        # The reference point for a place_at on a knob should be its base.
        z_knob_base = knob.base
        # Set a low, safe hover height based on the knob's top.
        z_knob_hover = knob.top + 0.02

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # The knob is near the end that slides out.
        # Determine slide direction: projection of (knob - box) onto box axis.
        diff = np.array(knob.center) - np.array(box.center)
        slide_dir = box.axis if np.dot(diff, box.axis) > 0 else -box.axis
        
        # Slide distance is 7.8-8.6 cm.
        open_xy = orig_knob_center + slide_dir * 0.082
        
        # Define the target place for the knob. 
        # We use a lower hover to avoid unreachable errors (joint limits).
        dest_open = place_at(open_xy, z=z_knob_base, hover=z_knob_hover)
        
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside
    with step(r, 'fetch_block') as s:
        # Look again to find the block now that the lid is open.
        sc = see(r)
        blocks = sc.all(kind='block')
        
        # The target block is the smallest block in the scene (approx 2cm).
        # We exclude the box (11cm) and pedestal (3.5cm).
        candidates = [b for b in blocks if b.id != box.id and b.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        
        block = min(candidates, key=lambda p: p.length)
        
        # Goal: put block on the pedestal.
        dest_block = place_on(pedestal, block)
        
        # Pick the block from inside the box. 
        # Use at='top' to ensure the gripper clears the box walls.
        held, why = pick_for(r, block, dest_block, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Look again to find the knob's current position.
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Return the knob to its original closed position.
        dest_closed = place_at(orig_knob_center, z=z_knob_base, hover=z_knob_hover)
        
        held, why = pick_for(r, knob, dest_closed)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None

