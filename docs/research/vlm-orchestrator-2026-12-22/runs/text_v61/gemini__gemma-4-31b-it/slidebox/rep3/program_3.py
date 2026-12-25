from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Open the sliding lid by grasping the knob and pulling it.
    2. Extract the block that was hidden inside.
    3. Place the block on the pedestal.
    4. Close the sliding lid.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        # The knob is a separate 'knob' part or part of a 'lid'.
        knob = sc.find('knob')
        if knob is None:
            # It might be seen as a 'lid' already.
            knob = sc.find('lid')
        
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the box. If it's a knob, it has 'on'. If it's a lid, it's on the box.
        box = knob.on if hasattr(knob, 'on') and knob.on is not None else sc.find('block', exclude=[knob])
        if box is None:
            return s.fail('perception')
        
        # The pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box, knob])
        if pedestal is None:
            return s.fail('perception')
        
        # Store initial knob state for closing later.
        # If it's a lid, we use the knob feature's center.
        knob_xy = np.array(knob.center) if knob.kind == 'knob' else np.array(knob.knob.center)
        knob_z = knob.grip.base if knob.kind == 'knob' else knob.knob.base_top # approximate
        orig_knob_xy = knob_xy.copy()

    # Calculate sliding direction: from box center towards the knob.
    vec = knob_xy - np.array(box.center)
    dir_norm = vec / np.linalg.norm(vec)
    
    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # The lid slides out ~8 cm.
        open_xy = orig_knob_xy + dir_norm * 0.082
        # Set a low hover to avoid lifting the lid too high off the rails,
        # which helps stability and reachability.
        open_place = place_at(open_xy, z=knob_z, hover=knob_z + 0.03)
        
        # Use a small lift to prevent the box from being dragged by the initial vertical motion.
        held, why = pick_for(r, knob, open_place, lift=0.005)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, open_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block inside the box should now be visible.
        # It's a block that isn't the box or the pedestal.
        block = sc.find('block', exclude=[box, pedestal])
        if block is None:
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
        # Re-identify the knob/lid to get the current position.
        knob_now = sc.find('knob')
        if knob_now is None:
            knob_now = sc.find('lid')
        
        if knob_now is None:
            return s.fail('perception')
            
        # Slide the knob back to its original starting position.
        close_place = place_at(orig_knob_xy, z=knob_z, hover=knob_z + 0.03)
        
        held, why = pick_for(r, knob_now, close_place, lift=0.005)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, close_place)
        if why:
            return s.fail(why)

    return None

