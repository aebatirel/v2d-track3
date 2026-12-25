from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Identify the box, lid (knob), and pedestal.
    2. Slide the lid open using the knob.
    3. Extract the block and place it on the pedestal.
    4. Slide the lid closed using the knob.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is 'on' the lid, but the library may group the lid and box as one 'block'.
        box_lid = knob.on
        if box_lid is None:
            return s.fail('perception')
            
        # The pedestal is another block in the scene.
        # The box (including lid) is the larger block.
        blocks = sc.all(kind='block')
        # Filter out the box/lid part to find the pedestal.
        others = [b for b in blocks if b.id != box_lid.id]
        if not others:
            return s.fail('perception')
        
        # The pedestal is the smallest remaining block.
        pedestal = min(others, key=lambda b: b.length * b.width)
        
        # Determine sliding direction: the lid slides out from the end where the knob is.
        # The box's long side is along box_lid.axis.
        vec = np.array(knob.center) - np.array(box_lid.center)
        proj = np.dot(vec, box_lid.axis)
        slide_dir = box_lid.axis if proj > 0 else -box_lid.axis
        
        # Store original position for closing.
        closed_xy = np.array(knob.center)
        
        # Slide the lid out by approx 8 cm (range 7.8-8.6).
        open_xy = closed_xy + slide_dir * 0.08
        z_ref = box_lid.top

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # We use place_at as a target for pick_for to optimize the grasp for the move.
        open_place = place_at(open_xy, z=z_ref)
        
        # The lid is constrained by rails; we must disable tracking error and use a tiny lift.
        # Using lift=0.001 and track_max=None prevents the robot from trying to lift the box.
        held, why = pick_for(r, knob, open_place, lift=0.001, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Move linearly to slide the lid without dragging the box.
        # TCP must be a 3D point.
        tcp_end = held.tcp_for(np.r_[open_xy, z_ref], 0)
        r.move_line(tcp_end, held.plan.R, T=2.0)
        
        # Release and fold away.
        r.open(0.05)
        r.home()

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block is now visible inside the box. It is a block that is neither the box nor pedestal.
        # We exclude the box (box_lid) and the pedestal.
        block = sc.find('block', exclude=(box_lid, pedestal))
        if block is None:
            return s.fail('perception')
        
        # Place the block on the pedestal, aligned with its faces.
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
        # Re-find the knob to account for any shift.
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
            
        # Return to the original closed position.
        close_place = place_at(closed_xy, z=z_ref)
        
        held, why = pick_for(r, knob_now, close_place, lift=0.001, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Move linearly back to closed.
        tcp_end = held.tcp_for(np.r_[closed_xy, z_ref], 0)
        r.move_line(tcp_end, held.plan.R, T=2.0)
        
        # Release and fold away.
        r.open(0.05)
        r.home()

    return None

