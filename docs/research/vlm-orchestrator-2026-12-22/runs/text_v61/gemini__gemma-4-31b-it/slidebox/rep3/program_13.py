from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Slide the lid open using the knob.
    2. Extract the block and place it on the pedestal.
    3. Slide the lid closed.
    
    Constraint: The box must not be dragged. This means we must avoid lifting
    the lid (which is constrained by rails) and instead move it horizontally.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Box is the largest block.
        box = sc.find('block')
        if box is None:
            return s.fail('perception')
            
        # Pedestal is the smallest block that isn't the box.
        blocks = sc.all(kind='block')
        others = [b for b in blocks if b.id != box.id]
        if not others:
            return s.fail('perception')
        pedestal = min(others, key=lambda b: b.length * b.width)

        # Identify the knob. It might be a 'knob' part or a feature of a 'lid'.
        knob_part = sc.find('knob')
        if knob_part:
            knob_center = np.array(knob_part.center)
            target_for_slide = knob_part
        else:
            lid_part = sc.find('lid')
            if lid_part and lid_part.knob:
                knob_center = np.array(lid_part.knob.center)
                target_for_slide = lid_part
            else:
                return s.fail('perception')

        # Determine sliding direction (along box's long axis).
        box_axis = np.array(box.axis)
        vec_box_to_knob = knob_center - np.array(box.center)
        # Slide direction is along the axis, pointing toward the knob.
        slide_dir = box_axis * np.sign(np.dot(box_axis, vec_box_to_knob))
        
        initial_knob_center = knob_center

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # To avoid dragging the box, we must grasp the knob and move horizontally
        # without a significant vertical lift, as the lid is in rails.
        # Use lower-level 'pick' with lift=0 to avoid pulling the box.
        held = pick(r, target_for_slide, lift=0, retries=2)
        if held is None:
            return s.fail('grasp_miss')
        
        # Record the TCP height after the pick to maintain it during the slide.
        current_z = r.tcp()[2]
        open_xy = initial_knob_center + slide_dir * 0.085
        
        # Move linearly to the open position.
        # Use topdown_R to keep the gripper orientation consistent.
        r.move_line(np.r_[open_xy, current_z], topdown_R(held.plan.az), T=2.0)
        
        r.open(0.05)
        r.home()

    # --- Phase 3: Extract the Block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block is a small block inside the box.
        # Exclude the box and the pedestal.
        block = sc.find('block', exclude=(box, pedestal))
        if block is None:
            # Fallback search.
            blocks = sc.all(kind='block')
            candidates = [b for b in blocks if b.id != pedestal.id and b.id != box.id]
            if not candidates:
                return s.fail('perception')
            block = min(candidates, key=lambda b: b.length * b.width)
        
        # Goal: place on pedestal, aligned with pedestal's faces.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # For the block, we can use the high-level pick_for/put because it's not constrained.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Re-identify the knob for the return trip.
        knob_now = sc.find('knob')
        if knob_now:
            target_now = knob_now
        else:
            lid_now = sc.find('lid')
            if lid_now:
                target_now = lid_now
            else:
                return s.fail('perception')
            
        # Grasp and slide back to the initial center.
        held = pick(r, target_now, lift=0, retries=2)
        if held is None:
            return s.fail('grasp_miss')
            
        current_z = r.tcp()[2]
        r.move_line(np.r_[initial_knob_center, current_z], topdown_R(held.plan.az), T=2.0)
        
        r.open(0.05)
        r.home()

    return None
