from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Identify the box, lid, knob, and pedestal.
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
        
        lid = knob.on
        if lid is None:
            return s.fail('perception')
            
        blocks = sc.all(kind='block')
        if len(blocks) < 3: # Box, Lid, Pedestal
            return s.fail('perception')
            
        # The box is the largest block that is not the lid.
        box = max([b for b in blocks if b.id != lid.id], key=lambda b: b.length * b.width)
        # The pedestal is the smallest remaining block.
        pedestal = min([b for b in blocks if b.id != lid.id and b.id != box.id], key=lambda b: b.length * b.width)
        
        # Determine sliding direction: the knob is at the end that slides out.
        vec = np.array(knob.center) - np.array(box.center)
        proj = np.dot(vec, box.axis)
        slide_dir = box.axis if proj > 0 else -box.axis
        
        # Store original position and target.
        closed_xy = np.array(knob.center)
        # Slide the lid 7.5 cm, which is enough to expose the block.
        open_xy = closed_xy + slide_dir * 0.075
        z_ref = box.top

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # Target Place for pick_for to optimize the grasp.
        open_place = place_at(open_xy, z=z_ref)
        
        # Use a small lift to avoid disturbing the box while ensuring the lid is clear of rails.
        held, why = pick_for(r, knob, open_place, lift=0.01, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Move linearly to the target to avoid dragging the box.
        # TCP must be a 3D point.
        tcp_end = held.tcp_for(np.r_[open_xy, z_ref], 0)
        r.move_line(tcp_end, held.plan.R, T=2.0)
        
        # Release and home.
        r.open(0.05)
        r.lift(0.05, held.plan.R, T=1.0)
        r.home()

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block is the only block left that is not the box, lid, or pedestal.
        block = sc.find('block', exclude=(box, lid, pedestal))
        if block is None:
            return s.fail('perception')
        
        # Place the block on the pedestal, aligning its faces with the pedestal's.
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
        # Re-find the knob to account for any slight movement.
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
            
        # Plan the return to the closed position.
        close_place = place_at(closed_xy, z=z_ref)
        
        held, why = pick_for(r, knob_now, close_place, lift=0.01, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Move linearly back to closed.
        tcp_end = held.tcp_for(np.r_[closed_xy, z_ref], 0)
        r.move_line(tcp_end, held.plan.R, T=2.0)
        
        # Release and home.
        r.open(0.05)
        r.lift(0.05, held.plan.R, T=1.0)
        r.home()

    return None
