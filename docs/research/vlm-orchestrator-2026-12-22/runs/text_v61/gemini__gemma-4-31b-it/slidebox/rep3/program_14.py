from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the box, pedestal, and the knob on the lid.
    2. Slide the lid open using the knob.
    3. Extract the block and place it on the pedestal.
    4. Slide the lid closed again.
    
    Constraint: The box must not be dragged.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Box is the largest block.
        box = sc.find('block')
        if box is None:
            return s.fail('perception')
            
        # Pedestal is the other block.
        blocks = sc.all(kind='block')
        others = [b for b in blocks if b.id != box.id]
        if not others:
            return s.fail('perception')
        pedestal = others[0] # There are only two blocks on the table at the start.

        # Identify the knob. It is a separate part of kind 'knob'.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')

        # Determine sliding direction (along box's long axis).
        # The lid slides out over the end the knob is near.
        box_axis = np.array(box.axis)
        vec_box_to_knob = np.array(knob.center) - np.array(box.center)
        slide_dir = box_axis * np.sign(np.dot(box_axis, vec_box_to_knob))
        
        initial_knob_xy = np.array(knob.center)

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Define a destination for the open position to help pick_for plan the grasp.
        # Max slide is ~8.6 cm.
        open_xy = initial_knob_xy + slide_dir * 0.082
        dest_open = place_at(open_xy)
        
        # Use a very small lift to avoid pulling the box upwards.
        held, why = pick_for(r, knob, dest_open, lift=0.005)
        if held is None:
            return s.fail(why)
        
        # Maintain the current Z height to keep the slide purely horizontal.
        current_z = r.tcp()[2]
        r.move_line(np.r_[open_xy, current_z], topdown_R(held.plan.az), T=2.0)
        
        r.open(0.05)
        r.home()

    # --- Phase 3: Extract the Block ---
    with step(r, 'get_block') as s:
        # Look again to see the block now revealed.
        sc = see(r)
        
        # The block is a small block inside the box.
        block = sc.find('block', exclude=(box, pedestal))
        if block is None:
            return s.fail('perception')
        
        # Goal: place on pedestal, aligned with pedestal's faces.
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
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
            
        # Slide back to the initial center.
        dest_closed = place_at(initial_knob_xy)
        
        held, why = pick_for(r, knob_now, dest_closed, lift=0.005)
        if held is None:
            return s.fail(why)
            
        current_z = r.tcp()[2]
        r.move_line(np.r_[initial_knob_xy, current_z], topdown_R(held.plan.az), T=2.0)
        
        r.open(0.05)
        r.home()

    return None
