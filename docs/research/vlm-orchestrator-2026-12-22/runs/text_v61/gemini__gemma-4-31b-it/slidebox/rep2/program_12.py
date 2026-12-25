from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Slide the lid open by its knob (without lifting the lid).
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
        sorted_blocks = sorted(all_blocks, key=lambda p: p.length, reverse=True)
        box = sorted_blocks[0]
        
        if len(sorted_blocks) < 2:
            return s.fail('perception')
        pedestal = sorted_blocks[1]
        
        # Save initial knob center for closing.
        knob_init_center = np.array(knob.center)
        
        # Determine the direction the lid slides.
        # The lid slides along the box's long axis.
        box_u = np.array(box.axis)
        vec_box_to_knob = knob_init_center - np.array(box.center)
        slide_dir = np.sign(np.dot(vec_box_to_knob, box_u)) * box_u

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # We use grab() and move_line() instead of pick_for/put because 
        # put() lifts the part, which would pull the lid out of the rails.
        
        # Plan grasp for the knob: grip at middle height of the knob.
        # Knob height is ~18mm. We grip ~10mm below the top.
        # The 'floor' is the lid surface, which is level with the rails (box.top).
        plan = plan_grasp(r, knob.center, knob.width, knob.top, 
                          z=knob.top - 0.01, floor=box.top)
        
        held_k = grab(r, plan)
        if held_k is None:
            return s.fail('grasp_miss')
        
        # Target position for the knob when fully open (approx 8cm).
        open_xy = knob_init_center + slide_dir * 0.08
        
        # Use held.tcp_for to find the target TCP pose for the horizontal move.
        p_target, R_target = held_k.tcp_for(place_at(open_xy), turn=0)
        
        # Move linearly to slide the lid without lifting.
        r.move_line(p_target, R_target, T=2.0)
        
        # Release the knob.
        let_go(r, held_k)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        sc_after = see(r)
        
        # The block is the small square block now visible in the box.
        target_block = None
        all_blocks_now = sc_after.all('block')
        for p in all_blocks_now:
            # Exclude the box and the pedestal.
            if p.id == box.id or p.id == pedestal.id:
                continue
            if target_block is None or p.length < target_block.length:
                target_block = p
        
        if target_block is None:
            return s.fail('perception')
        
        # Pedestal might have shifted slightly; update it.
        pedestal_now = sc_after.get(pedestal)
        if pedestal_now is None:
            pedestal_now = sc_after.find('block', exclude=(box, target_block))
            if pedestal_now is None:
                return s.fail('perception')

        # Place the block on top of the pedestal.
        dest_ped = place_on(pedestal_now, target_block)
        
        # Now we can use the high-level pick_for/put because the block is free.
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
            
        # Grasp the knob again to slide it back.
        plan_close = plan_grasp(r, curr_knob.center, curr_knob.width, curr_knob.top, 
                                z=curr_knob.top - 0.01, floor=box.top)
        
        held_k, why = (None, 'grasp_miss')
        # We can use grab() directly.
        held_k = grab(r, plan_close)
        if held_k is None:
            return s.fail('grasp_miss')
        
        # Target position is the original knob center.
        p_start, R_start = held_k.tcp_for(place_at(knob_init_center), turn=0)
        
        # Move linearly to close the lid.
        r.move_line(p_start, R_start, T=2.0)
        
        # Release.
        let_go(r, held_k)

    return None


