from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Identify the box, lid (knob), and pedestal.
    2. Slide the lid open using the knob.
    3. Extract the block and place it on the pedestal.
    4. Slide the lid closed again.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is 'on' the lid (or the box if the lid is merged).
        lid = knob.on
        if lid is None:
            return s.fail('perception')
            
        # The box is either the lid's base or the lid itself.
        box = lid.on if lid.on else lid
        
        # The pedestal is a block that is neither the box nor the lid.
        blocks = sc.all(kind='block')
        others = [b for b in blocks if b.id != lid.id and b.id != box.id]
        if not others:
            return s.fail('perception')
        
        # The pedestal is the smallest remaining block.
        pedestal = min(others, key=lambda b: b.length * b.width)
        
        # Determine sliding direction.
        # If lid is a separate part, use its axis. If merged with box, use box axis.
        ref_part = lid if lid != box else box
        if ref_part.axis is not None:
            # Direction along the long axis that points towards the knob.
            vec_to_knob = np.array(knob.center) - np.array(ref_part.center)
            slide_dir = ref_part.axis * np.sign(np.dot(ref_part.axis, vec_to_knob))
        else:
            # Fallback to simple vector from center to knob.
            vec_to_knob = np.array(knob.center) - np.array(ref_part.center)
            dist = np.linalg.norm(vec_to_knob)
            slide_dir = vec_to_knob / dist if dist > 1e-3 else np.array([1, 0])
        
        # Reference z for the knob's underside (the lid surface).
        z_ref = knob.base if hasattr(knob, 'base') else (knob.top - 0.02)
        initial_knob_center = np.array(knob.center)

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # The lid slides out approx 8cm.
        # Use a low hover to avoid 'unreachable' failures for the SO-101 arm.
        open_xy = initial_knob_center + slide_dir * 0.08
        open_place = place_at(open_xy, z=z_ref, hover=z_ref + 0.03)
        
        held, why = pick_for(r, knob, open_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, open_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # Find the small square block inside the box.
        # It's a block that isn't the pedestal, the lid, or the box.
        block = sc.find('block', exclude=(lid, box, pedestal))
        if block is None:
            # Try looking for any block that isn't the pedestal/box/lid 
            # if find() fails (though it shouldn't).
            blocks = sc.all(kind='block')
            potential = [b for b in blocks if b.id != lid.id and b.id != box.id and b.id != pedestal.id]
            if not potential:
                return s.fail('perception')
            block = potential[0]
        
        # Goal: place on pedestal, aligned with pedestal's faces.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
            
        # Return to the original closed position.
        # Use a low hover again.
        closed_place = place_at(initial_knob_center, z=z_ref, hover=z_ref + 0.03)
        
        held, why = pick_for(r, knob_now, closed_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, closed_place)
        if why:
            return s.fail(why)

    return None

