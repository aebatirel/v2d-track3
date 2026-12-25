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
        
        # The lid is the block the knob is on
        lid = knob.on
        if lid is None:
            # Fallback: find the block that is closest to the knob and roughly the size of the box
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            lid = min(all_blocks, key=lambda p: np.linalg.norm(np.array(p.center) - np.array(knob.center)))

        # The box is the largest block in the scene
        all_blocks = sorted(sc.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks) < 2:
            return s.fail('perception')
        
        box = all_blocks[0]
        pedestal = all_blocks[1]
        
        # Record the initial knob position for closing the lid later.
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
        target_open_xy = knob_init_center + slide_dir * 0.08
        
        # To avoid 'later_unreachable' issues during pick_for (which validates the destination),
        # we use a Place that is simply the current position of the knob with a very low hover.
        # This provides a valid grasp for the robot to start with.
        grasp_place = place_at(knob.center, z=knob.top, hover=knob.top + 0.01)
        
        held_k, why = pick_for(r, knob, grasp_place, retries=2)
        if held_k is None:
            return s.fail(why)
        
        # Use move_line for a strictly horizontal motion to ensure the lid stays on the rails
        # and the box does not move.
        r.move_line(target_open_xy, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_after_open = see(r)
        # Find all blocks: box, pedestal, and the target block.
        all_blocks_now = sorted(sc_after_open.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks_now) < 3:
            # Expect: box (large), pedestal (medium), block (small).
            return s.fail('perception')
        
        # The smallest block is our target.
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
        # Look for the knob in its open position.
        sc_close = see(r)
        curr_knob = sc_close.find('knob')
        if curr_knob is None:
            return s.fail('perception')
            
        # Use the same low-hover strategy as in step 2 to get a valid grasp.
        grasp_place_close = place_at(curr_knob.center, z=curr_knob.top, hover=curr_knob.top + 0.01)
        
        held_k, why = pick_for(r, curr_knob, grasp_place_close, retries=2)
        if held_k is None:
            return s.fail(why)
        
        # Slide back to the initial center position to ensure it is fully closed.
        r.move_line(knob_init_center, topdown_R(held_k.plan.az), T=2.0)
        let_go(r, held_k)

    return None
