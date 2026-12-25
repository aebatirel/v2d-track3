from lib61 import *
import numpy as np

def get_knob_part(sc):
    """
    Find the knob. It could be identified as a 'knob' or as part of a 'lid'.
    """
    p = sc.find('knob')
    if p:
        return p
    p = sc.find('lid')
    if p:
        return p
    return None

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Slide the lid open by its knob.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed again.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = get_knob_part(sc)
        if knob is None:
            return s.fail('perception')
        
        # Distinguish blocks by size: Box (~11cm) > Pedestal (~3.5cm) > Block (~2cm)
        all_blocks = sorted(sc.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks) < 2:
            # The block inside is hidden, so we see the box and the pedestal.
            return s.fail('perception')
        
        box = all_blocks[0]
        pedestal = all_blocks[1]
        
        # Store initial knob position to return to it.
        if knob.kind == 'knob':
            knob_center_init = np.array(knob.center)
        else:
            knob_center_init = np.array(knob.knob.center)

    # Determine sliding direction: from box centre to knob centre.
    # The lid slides out over the end where the knob is.
    slide_dir = knob_center_init - np.array(box.center)
    slide_dir /= np.linalg.norm(slide_dir)

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out roughly 8cm.
        target_open_xy = knob_center_init + slide_dir * 0.08
        
        # To slide without lifting the box, we grasp and move_line.
        # pick_for needs a Place. Use place_at at the target.
        z_knob = knob.top if knob.kind == 'knob' else knob.knob.top
        dest_open = place_at(target_open_xy, z=z_knob)
        
        # Retry loop in case of kind change or miss.
        held_k = None
        for _ in range(3):
            sc_open = see(r)
            curr_knob = get_knob_part(sc_open)
            if curr_knob is None:
                break
            held_k, why = pick_for(r, curr_knob, dest_open, retries=2)
            if held_k:
                break
        
        if held_k is None:
            return s.fail('grasp_miss')
        
        # Use move_line to ensure a horizontal sliding motion.
        # We use the azimuth from the pick plan to keep the gripper oriented.
        r.move_line(target_open_xy, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_block = see(r)
        # Now the block should be visible. Find it (the smallest block).
        all_blocks_now = sorted(sc_block.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks_now) < 3:
            return s.fail('perception')
        
        # The block is the smallest one.
        block = all_blocks_now[-1]
        pedestal_now = all_blocks_now[1] # Second largest is usually the pedestal.
        
        # Place block on the pedestal.
        dest_ped = place_on(pedestal_now, block)
        
        held_b, why = pick_for(r, block, dest_ped, retries=2)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        target_closed_xy = knob_center_init
        
        # We need to find the knob again.
        sc_close = see(r)
        curr_knob = get_knob_part(sc_close)
        if curr_knob is None:
            return s.fail('perception')
            
        z_knob = curr_knob.top if curr_knob.kind == 'knob' else curr_knob.knob.top
        dest_closed = place_at(target_closed_xy, z=z_knob)
        
        held_k, why = pick_for(r, curr_knob, dest_closed, retries=2)
        if held_k is None:
            return s.fail(why)
            
        # Slide back to the initial position.
        r.move_line(target_closed_xy, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    return None
