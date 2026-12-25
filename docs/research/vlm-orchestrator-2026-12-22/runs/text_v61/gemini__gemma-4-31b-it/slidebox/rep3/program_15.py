from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the box, pedestal, and the knob on the lid.
    2. Slide the lid open using the knob.
    3. Extract the block and place it on the pedestal.
    4. Slide the lid closed again.
    
    Constraint: The box must not be dragged (max 15mm shift).
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The box is the largest block.
        box = sc.find('block')
        if box is None:
            return s.fail('perception')
            
        # Pedestal is the other block.
        blocks = sc.all(kind='block')
        others = [b for b in blocks if b.id != box.id]
        if not others:
            return s.fail('perception')
        pedestal = others[0]

        # Identify the knob. It is a separate part of kind 'knob'.
        knob = sc.find('knob')
        if knob is None:
            # Fallback: check if the lid is seen as a single 'lid' part.
            lid_part = sc.find('lid')
            if lid_part is None:
                return s.fail('perception')
            # If it's a lid, we can't easily use pick_for on the knob via the lid part,
            # but let's use the lid_part and hope the library's grips handle it.
            knob = lid_part

        # Determine sliding direction (along box's long axis).
        # The lid slides out over the end the knob is near.
        box_axis = np.array(box.axis)
        # Handle the case where knob is the lid_part
        knob_center = np.array(knob.knob['center']) if knob.kind == 'lid' else np.array(knob.center)
        vec_box_to_knob = knob_center - np.array(box.center)
        slide_dir = box_axis * np.sign(np.dot(box_axis, vec_box_to_knob))
        
        initial_knob_xy = knob_center

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Max slide is ~8.6 cm.
        open_xy = initial_knob_xy + slide_dir * 0.082
        dest_open = place_at(open_xy, z=knob.top if hasattr(knob, 'top') else 0.065)
        
        # Use 'at=mid' or 'at=top' for the knob to ensure a stable grip.
        # pick_for will plan the lift and trajectory.
        held, why = pick_for(r, knob, dest_open, at='mid')
        if held is None:
            return s.fail(why)
        
        # Use put to move the lid to the open position.
        # put handles the carry and descent.
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the Block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        
        # The block is now revealed inside the box.
        # It's a block, but not the box or pedestal.
        block = sc.find('block', exclude=(box, pedestal))
        if block is None:
            return s.fail('perception')
        
        # Place on pedestal, aligned with its faces.
        dest_block = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        held, why = pick_for(r, block, dest_block)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again (it may have changed ID or be seen as a lid).
        knob_now = sc.find('knob')
        if knob_now is None:
            knob_now = sc.find('lid')
            if knob_now is None:
                return s.fail('perception')
            
        dest_closed = place_at(initial_knob_xy, z=knob_now.top if hasattr(knob_now, 'top') else 0.065)
        
        held, why = pick_for(r, knob_now, dest_closed, at='mid')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None

