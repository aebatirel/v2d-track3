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
        
        # The lid is the block the knob is on.
        lid = knob.on
        if lid is None:
            # Fallback: the lid is a block near the knob.
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            lid = min(all_blocks, key=lambda p: np.linalg.norm(np.array(p.center) - np.array(knob.center)))

        # The box is the largest block in the scene.
        all_blocks = sorted(sc.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks) < 2:
            return s.fail('perception')
        
        box = all_blocks[0]
        pedestal = all_blocks[1]
        
        # Record the initial knob position for closing the lid later.
        knob_init_center = np.array(knob.center)
        
        # Determine the sliding direction. The lid slides along the box's long axis.
        # The knob is near the end that slides out.
        box_u = np.array(box.axis)
        slide_dir = np.sign(np.dot(knob_init_center - np.array(box.center), box_u)) * box_u

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # Target position: roughly 8cm from start.
        knob_open_xy = knob_init_center + slide_dir * 0.08
        
        # We need a Place to plan the grasp. To avoid 'later_unreachable' during a high-hover 
        # movement, we use a high hover and a z that corresponds to the knob's reference point.
        # Reference point for a block is the middle of its underside.
        knob_ref_z = knob.top - (knob.length / 2) # Approximately
        
        # Using a Place at the target position.
        open_place = place_at(knob_open_xy, z=knob_ref_z, hover=0.15)
        
        held_k, why = pick_for(r, knob, open_place, retries=2)
        if held_k is None:
            return s.fail(why)
        
        # put() handles the lift, carry, and descent. Since the lid is on rails, 
        # it will stop at the rail height. We use a slightly higher z in place_at
        # to ensure we don't press the lid too hard into the box, avoiding box movement.
        why = put(r, held_k, open_place, wait=0.1)
        if why:
            return s.fail(why)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_after_open = see(r)
        # Find all blocks: box, pedestal, and the target block.
        all_blocks_now = sorted(sc_after_open.all('block'), key=lambda p: p.length, reverse=True)
        if len(all_blocks_now) < 3:
            return s.fail('perception')
        
        # The smallest block is the target.
        block = all_blocks_now[-1]
        pedestal_now = all_blocks_now[1]
        
        # Target: on top of the pedestal.
        dest_ped = place_on(pedestal_now, block)
        
        held_b, why = pick_for(r, block, dest_ped, retries=2)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        sc_close = see(r)
        curr_knob = sc_close.find('knob')
        if curr_knob is None:
            return s.fail('perception')
            
        # Return the knob to the initial position.
        close_place = place_at(knob_init_center, z=curr_knob.top - (curr_knob.length/2), hover=0.15)
        
        held_k, why = pick_for(r, curr_knob, close_place, retries=2)
        if held_k is None:
            return s.fail(why)
        
        why = put(r, held_k, close_place, wait=0.1)
        if why:
            return s.fail(why)

    return None

