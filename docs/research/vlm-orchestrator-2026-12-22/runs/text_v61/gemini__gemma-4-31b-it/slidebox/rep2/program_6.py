from lib61 import *
import numpy as np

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
        # The knob is a separate part of kind 'knob'
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Distinguish blocks by size: Box (~11cm) > Pedestal (~3.5cm) > Block (~2cm)
        all_blocks = sorted(sc.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks) < 2:
            # We expect at least the box and the pedestal.
            return s.fail('perception')
        
        box = all_blocks[0]
        pedestal = all_blocks[1]
        
        # Store initial knob position and sliding direction.
        knob_center_init = np.array(knob.center)
        box_center = np.array(box.center)
        slide_dir = knob_center_init - box_center
        slide_dir /= np.linalg.norm(slide_dir)

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out roughly 8cm.
        target_open_xy = knob_center_init + slide_dir * 0.08
        
        # To avoid 'later_unreachable' errors caused by high hover in a Place,
        # we pick the knob using a dummy place at its current position, then use move_line.
        # This ensures the reachability check for pick_for is minimal.
        dummy_place_open = place_at(knob.center, z=knob.top)
        
        held_k, why = pick_for(r, knob, dummy_place_open, retries=2)
        if held_k is None:
            return s.fail(why)
        
        # Use move_line to ensure a strict horizontal sliding motion to avoid dragging the box.
        # Use the azimuth from the pick plan to keep the gripper orientation consistent.
        r.move_line(target_open_xy, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_block = see(r)
        # Now the block should be visible.
        all_blocks_now = sorted(sc_block.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks_now) < 3:
            # Block should have appeared.
            return s.fail('perception')
        
        # The block is the smallest one.
        block = all_blocks_now[-1]
        # Pedestal is the middle sized one.
        pedestal_now = all_blocks_now[1]
        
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
        # Target is the original position.
        target_closed_xy = knob_center_init
        
        sc_close = see(r)
        curr_knob = sc_close.find('knob')
        if curr_knob is None:
            return s.fail('perception')
            
        # Use dummy place at current location to avoid reachability issues with target’s hover.
        dummy_place_close = place_at(curr_knob.center, z=curr_knob.top)
        
        held_k, why = pick_for(r, curr_knob, dummy_place_close, retries=2)
        if held_k is None:
            return s.fail(why)
            
        # Slide back to the initial position.
        r.move_line(target_closed_xy, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    return None
