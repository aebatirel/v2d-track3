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
        
        # The knob is 'on' the lid.
        lid = knob.on
        if lid is None:
            return s.fail('perception')
            
        # The lid is 'on' the box.
        box = lid.on
        if box is None:
            # If lid.on is None, the lid and box might be seen as one 'block'.
            # We handle this by treating lid as the primary reference for the box.
            box = lid
            
        # The pedestal is another block in the scene.
        blocks = sc.all(kind='block')
        others = [b for b in blocks if b.id != lid.id and b.id != box.id]
        if not others:
            return s.fail('perception')
        
        # The pedestal is the smallest remaining block.
        pedestal = min(others, key=lambda b: b.length * b.width)
        
        # Determine sliding direction: the lid slides out over the end where the knob is.
        # The vector from lid center to knob center points in the slide direction.
        vec = np.array(knob.center) - np.array(lid.center)
        dist_knob = np.linalg.norm(vec)
        if dist_knob < 1e-3:
            # Fallback to lid axis if knob is exactly at center (unlikely)
            slide_dir = lid.axis
        else:
            slide_dir = vec / dist_knob
        
        # Store original position for closing.
        closed_xy = np.array(knob.center)
        
        # Slide the lid out by approx 8 cm.
        open_xy = closed_xy + slide_dir * 0.08
        # TCP height should be relative to the knob.
        z_ref = knob.top

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # Use place_at as a target for pick_for to optimize the grasp for the linear move.
        open_place = place_at(open_xy, z=z_ref)
        
        # Constrained by rails: disable tracking error and use a tiny lift to prevent jams.
        held, why = pick_for(r, knob, open_place, lift=0.001, track_max=None)
        if held is None:
            return s.fail(why)
        
        # TCP must be calculated for the target position. 
        # held.tcp_for returns (point, rotation) in v2.
        tcp_target = held.tcp_for(np.r_[open_xy, z_ref], 0)
        r.move_line(tcp_target[0], tcp_target[1], T=2.0)
        
        # Release and fold away.
        r.open(0.05)
        r.home()

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block is now visible inside the box.
        # It is a block that is neither the lid, the box, nor the pedestal.
        block = sc.find('block', exclude=(lid, box, pedestal))
        if block is None:
            return s.fail('perception')
        
        # Place the block on the pedestal, aligned with the pedestal's faces.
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
            
        # Return the lid to the original closed position.
        close_place = place_at(closed_xy, z=z_ref)
        
        held, why = pick_for(r, knob_now, close_place, lift=0.001, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Move linearly back to the closed state.
        tcp_target = held.tcp_for(np.r_[closed_xy, z_ref], 0)
        r.move_line(tcp_target[0], tcp_target[1], T=2.0)
        
        # Release and fold away.
        r.open(0.05)
        r.home()

    return None
