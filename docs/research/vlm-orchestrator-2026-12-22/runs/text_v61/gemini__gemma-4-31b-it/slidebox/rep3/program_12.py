from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Open the lid by sliding it using the knob.
    2. Extract the block and place it on the pedestal.
    3. Slide the lid closed.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        
        # The target for gripping is the knob. 
        # It might be seen as a separate 'knob' part or merged into a 'lid' part.
        knob_part = sc.find('knob')
        lid_part = sc.find('lid')
        
        # The box is the largest block.
        box = sc.find('block')
        if box is None:
            return s.fail('perception')
            
        # The pedestal is the smallest block that isn't the box.
        blocks = sc.all(kind='block')
        others = [b for b in blocks if b.id != box.id]
        if not others:
            return s.fail('perception')
        pedestal = min(others, key=lambda b: b.length * b.width)

        # Identify the lid part and the knob's center.
        # If a separate 'knob' part exists, use it. Otherwise, use the 'lid' part.
        if knob_part:
            target_part = knob_part
            knob_center = np.array(knob_part.center)
            # The lid is the part the knob is on.
            lid = knob_part.on if knob_part.on else knob_part
        elif lid_part:
            target_part = lid_part
            knob_center = np.array(lid_part.knob.center)
            lid = lid_part
        else:
            return s.fail('perception')

        # Determine sliding direction.
        # The lid slides along the box's long axis.
        box_axis = np.array(box.axis)
        vec_box_to_knob = knob_center - np.array(box.center)
        # Direction is along the axis, pointing toward the end where the knob is.
        slide_dir = box_axis * np.sign(np.dot(box_axis, vec_box_to_knob))
        
        initial_knob_center = knob_center
        # Lid height is approx 4.8 cm.
        lid_z = 0.048 

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # Slide the lid open by approx 8 cm.
        open_xy = initial_knob_center + slide_dir * 0.08
        # Use a high hover to clear the box walls.
        open_place = place_at(open_xy, z=lid_z, hover=lid_z + 0.06)
        
        held, why = pick_for(r, target_part, open_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, open_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block is a small block inside the box.
        # Exclude the box and the pedestal.
        block = sc.find('block', exclude=(box, pedestal))
        if block is None:
            # Fallback: smallest block that isn't the pedestal.
            blocks = sc.all(kind='block')
            candidates = [b for b in blocks if b.id != pedestal.id and b.id != box.id]
            if not candidates:
                return s.fail('perception')
            block = min(candidates, key=lambda b: b.length * b.width)
        
        # Goal: place on pedestal, aligned with pedestal's faces.
        # We use the pedestal's yaw for orientation.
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
        # Re-identify the lid/knob.
        knob_now = sc.find('knob')
        lid_now = sc.find('lid')
        
        if knob_now:
            target_now = knob_now
        elif lid_now:
            target_now = lid_now
        else:
            return s.fail('perception')
            
        # Return to original position.
        closed_place = place_at(initial_knob_center, z=lid_z, hover=lid_z + 0.06)
        
        held, why = pick_for(r, target_now, closed_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, closed_place)
        if why:
            return s.fail(why)

    return None
