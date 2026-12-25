from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Open the sliding lid using its knob.
    2. Extract the block from the box.
    3. Place the block on the pedestal.
    4. Close the sliding lid.
    """

    # --- Phase 1: Identification ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the lid, and the lid is flush with the box.
        # Based on the API and traces, knob.on is the assembly (box+lid).
        box = knob.on
        if box is None:
            return s.fail('perception')
        
        # The pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        # Save initial knob position to close it precisely later.
        orig_knob_center = np.array(knob.center)
        
    # Calculate sliding direction: from the box center towards the knob center.
    # The lid slides out over the end where the knob is located.
    vec = np.array(knob.center) - np.array(box.center)
    dir_norm = vec / np.linalg.norm(vec)
    
    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # The lid slides out between 7.8 and 8.6 cm. Target ~8.5 cm to ensure it's open.
        open_xy = orig_knob_center + dir_norm * 0.085
        
        # Use the knob's base height to ensure a horizontal slide without pushing down.
        # knob.grip contains the 'base' height (middle of underside).
        z_knob = knob.grip.base if hasattr(knob, 'grip') else knob.top - 0.01
        open_place = place_at(open_xy, z=z_knob)
        
        held, why = pick_for(r, knob, open_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, open_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block inside the box is now visible.
        # It is a block that is not the box or the pedestal.
        block = sc.find('block', exclude=[box, pedestal])
        if block is None:
            # It might be seen as a different kind or very small, 
            # but the task says it's a square block.
            return s.fail('perception')
        
        # Target: place the block on the pedestal.
        dest = place_on(pedestal, block)
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again to ensure we have the current pose.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Slide the knob back to its original starting position.
        close_place = place_at(orig_knob_center, z=knob.grip.base if hasattr(knob, 'grip') else knob.top - 0.01)
        
        held, why = pick_for(r, knob, close_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, close_place)
        if why:
            return s.fail(why)

    return None

