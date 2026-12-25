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
        
        # The lid is what the knob is on.
        lid = knob.on
        if lid is None:
            # Fallback: find the part that looks like a lid or is a block near the knob.
            lid = sc.find('lid')
            if lid is None:
                all_blocks = sc.all('block')
                if not all_blocks:
                    return s.fail('perception')
                lid = min(all_blocks, key=lambda p: np.linalg.norm(np.array(p.center) - np.array(knob.center)))

        # The box is the largest block (excluding the lid if it's a block).
        all_blocks = sorted(sc.all('block'), key=lambda p: p.length, reverse=True)
        # Filter out the lid from the blocks list to find the box and pedestal correctly.
        blocks_no_lid = [p for p in all_blocks if p != lid]
        if len(blocks_no_lid) < 2:
            return s.fail('perception')
        
        box = blocks_no_lid[0]
        pedestal = blocks_no_lid[1]
        
        # Initial knob position for closing later.
        knob_init_center = np.array(knob.center)
        
        # Determine the sliding direction. Lid slides along the box's long axis.
        box_u = np.array(box.axis)
        # The knob is near the end that slides out.
        slide_dir = np.sign(np.dot(knob_init_center - np.array(box.center), box_u)) * box_u

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # Lid slides out about 8cm.
        knob_open_xy = knob_init_center + slide_dir * 0.08
        
        # Use a lower hover to ensure reachability and minimize box movement.
        # The z for place_at is the height of the reference point (underside of knob).
        # Knob is ~2cm tall, lid top is ~4.8cm. Reference point ~ 2.8cm to 4cm.
        knob_ref_z = lid.top - 0.01 if lid else knob.top - 0.01
        
        open_place = place_at(knob_open_xy, z=knob_ref_z, hover=0.08)
        
        held_k, why = pick_for(r, knob, open_place, retries=2)
        if held_k is None:
            return s.fail(why)
        
        # Lower hover in put is handled by the place's hover.
        why = put(r, held_k, open_place, wait=0.1)
        if why:
            return s.fail(why)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_after_open = see(r)
        # Find the target block: the smallest block that isn't the box, pedestal, or lid.
        all_blocks_now = sorted(sc_after_open.all('block'), key=lambda p: p.length, reverse=True)
        
        # The box is still the largest, pedestal is usually second largest.
        # The target block is the smallest.
        target_block = None
        for p in reversed(all_blocks_now):
            # Exclude the box and pedestal. 
            # We identify them by ID or by size relative to the others.
            if p.id == box.id or p.id == pedestal.id or p == lid:
                continue
            target_block = p
            break
            
        if target_block is None:
            # Fallback: if we can't find a distinct small block, try to find one near the box center.
            target_block = sc_after_open.find('block', near=box.center, exclude=(box, pedestal, lid))
            if target_block is None:
                return s.fail('perception')
        
        # Update pedestal identity in the new look.
        pedestal_now = sc_after_open.get(pedestal)
        if pedestal_now is None:
            pedestal_now = sc_after_open.find('block', near=pedestal.center, exclude=(box, target_block, lid))
            if pedestal_now is None:
                return s.fail('perception')

        dest_ped = place_on(pedestal_now, target_block)
        
        held_b, why = pick_for(r, target_block, dest_ped, retries=2)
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
        close_place = place_at(knob_init_center, z=knob_ref_z, hover=0.08)
        
        held_k, why = pick_for(r, curr_knob, close_place, retries=2)
        if held_k is None:
            return s.fail(why)
        
        why = put(r, held_k, close_place, wait=0.1)
        if why:
            return s.fail(why)

    return None
