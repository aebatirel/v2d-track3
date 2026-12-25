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
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Distinguish blocks by size: Box (~11cm) > Pedestal (~3.5cm)
        all_blocks = sorted(sc.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks) < 2:
            return s.fail('perception')
        
        box = all_blocks[0]
        pedestal = all_blocks[1]
        
        # Store initial knob position and sliding direction.
        knob_init_center = np.array(knob.center)
        box_center = np.array(box.center)
        # The lid slides out from the center towards the knob.
        slide_dir = knob_init_center - box_center
        dist_to_center = np.linalg.norm(slide_dir)
        if dist_to_center < 1e-3:
            return s.fail('perception')
        slide_dir /= dist_to_center

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out roughly 8cm.
        # Use a conservative open distance to avoid hitting end-stops too hard.
        target_open_xy = knob_init_center + slide_dir * 0.08
        
        # To avoid 'later_unreachable' caused by default high hover (z+4cm), 
        # we use a lower hover. The robot is close to the base, and high 
        # wrist positions can be harder to reach.
        dummy_place_open = place_at(knob.center, z=knob.top, hover=knob.top + 0.02)
        
        held_k, why = pick_for(r, knob, dummy_place_open, retries=2)
        if held_k is None:
            return s.fail(why)
        
        # Use move_line for a strictly horizontal motion to prevent dragging the box.
        # T=2.0s is a slow, steady slide.
        r.move_line(target_open_xy, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_after_open = see(r)
        # Block should now be visible inside the box.
        all_blocks_now = sorted(sc_after_open.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks_now) < 3:
            # We expect: box, pedestal, and the block.
            return s.fail('perception')
        
        # The block is the smallest block.
        block = all_blocks_now[-1]
        pedestal_now = all_blocks_now[1]
        
        # Define destination: on top of the pedestal.
        dest_ped = place_on(pedestal_now, block)
        
        held_b, why = pick_for(r, block, dest_ped, retries=2)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        # Target is the original position to ensure it's fully closed.
        target_closed_xy = knob_init_center
        
        sc_close = see(r)
        curr_knob = sc_close.find('knob')
        if curr_knob is None:
            return s.fail('perception')
            
        # Use the same low-hover strategy as in step 2.
        dummy_place_close = place_at(curr_knob.center, z=curr_knob.top, hover=curr_knob.top + 0.02)
        
        held_k, why = pick_for(r, curr_knob, dummy_place_close, retries=2)
        if held_k is None:
            return s.fail(why)
            
        # Slide back to initial position.
        r.move_line(target_closed_xy, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    return None

