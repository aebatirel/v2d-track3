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
        
        # The box is the largest block seen.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        # Identify the box and the pedestal based on size.
        # The box is the longest, the pedestal is the second longest.
        sorted_blocks = sorted(all_blocks, key=lambda p: p.length, reverse=True)
        box = sorted_blocks[0]
        
        if len(sorted_blocks) < 2:
            return s.fail('perception')
        pedestal = sorted_blocks[1]
        
        # The lid is what the knob is on. Often seen as part of the box.
        # If lid is a separate block, we should track it.
        lid = knob.on
        
        # Initial knob position for closing later.
        knob_init_center = np.array(knob.center)
        
        # The lid slides along the box's long axis.
        box_u = np.array(box.axis)
        box_center = np.array(box.center)
        # The knob is near the end that slides out.
        slide_dir = np.sign(np.dot(knob_init_center - box_center, box_u)) * box_u

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # Lid slides out about 8cm.
        knob_open_xy = knob_init_center + slide_dir * 0.08
        
        # Reference point for the knob (underside) is the lid's top surface.
        # The lid surface is roughly the box top.
        z_knob_ref = box.top
        
        # Low hover to avoid unreachable labels.
        open_place = place_at(knob_open_xy, z=z_knob_ref, hover=0.06)
        
        held_k, why = pick_for(r, knob, open_place, retries=2)
        if held_k is None:
            return s.fail(why)
        
        why = put(r, held_k, open_place, wait=0.2)
        if why:
            return s.fail(why)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_after = see(r)
        
        # Find the target block: the smallest block that isn't the box or pedestal.
        all_blocks_now = sc_after.all('block')
        target_block = None
        for p in all_blocks_now:
            if p.id == box.id or p.id == pedestal.id:
                continue
            if target_block is None or p.length < target_block.length:
                target_block = p
        
        if target_block is None:
            # Fallback: look for a block near the box's center.
            target_block = sc_after.find('block', near=box.center, exclude=(box, pedestal))
            if target_block is None:
                return s.fail('perception')
        
        # Update pedestal identity in the new look.
        pedestal_now = sc_after.get(pedestal)
        if pedestal_now is None:
            pedestal_now = sc_after.find('block', exclude=(box, target_block))
            if pedestal_now is None:
                return s.fail('perception')

        # Place the block on top of the pedestal.
        dest_ped = place_on(pedestal_now, target_block)
        
        # Use a mid-height grasp for the block inside the box.
        held_b, why = pick_for(r, target_block, dest_ped, at='mid', retries=2)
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
            
        # Return the knob to its initial position.
        close_place = place_at(knob_init_center, z=z_knob_ref, hover=0.06)
        
        held_k, why = pick_for(r, curr_knob, close_place, retries=2)
        if held_k is None:
            return s.fail(why)
        
        why = put(r, held_k, close_place, wait=0.2)
        if why:
            return s.fail(why)

    return None
