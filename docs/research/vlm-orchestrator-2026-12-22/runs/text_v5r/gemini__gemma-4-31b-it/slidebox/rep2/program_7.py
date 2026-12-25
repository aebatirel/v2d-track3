from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    
    Engineering choices:
    - The lid's 'center' is defined as the knob's center.
    - The slide direction is ±lid.axis. The correct sign is determined by the vector from 
      the box's center to the knob's center.
    - To slide the lid without lifting it (which would disrupt the rails), we use 
      pick_for to plan a reachable grasp and then r.move_line to move it.
    - The box and pedestal are both 'block' kinds; the box is significantly larger.
    """

    # Phase 1: Identify scene components
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        all_blocks = sc.all('block')
        
        if lid is None or len(all_blocks) < 2:
            return s.fail('perception')
        
        # Box is the largest block, pedestal is the smaller one.
        box = max(all_blocks, key=lambda b: b.length)
        pedestal = min(all_blocks, key=lambda b: b.length)
        
        # Store the original knob position for closing later.
        original_knob_pos = np.array(lid.center)
        
        # Determine the slide direction (±lid.axis).
        # The knob is at the end that slides out.
        vec_box_to_knob = original_knob_pos - np.array(box.center)
        slide_dir = lid.axis if np.dot(vec_box_to_knob, lid.axis) > 0 else -lid.axis
        
        s.note(lid_id=lid.id, box_id=box.id, pedestal_id=pedestal.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Lid opens approx 8cm. We target 8.5cm.
        open_pos = original_knob_pos + slide_dir * 0.085
        # Place at the top of the knob.
        place_open = place_at(open_pos, z=lid.top)
        
        held, why = pick_for(r, lid, place_open)
        if why:
            return s.fail(why)
        
        # Move along the rail to the open position.
        tcp_open = held.tcp_for(place_open)
        r.move_line(tcp_open, R=held.plan.R, T=2.0)
        # Release and rise slightly without lifting the lid.
        let_go(r, held, up=0.03)
        
        s.note(open_pos=open_pos)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block to fetch is the block that is not the pedestal or the box.
        # We use the IDs to exclude them.
        fetched_block = sc.find('block', exclude=[pedestal, box])
        
        if fetched_block is None:
            return s.fail('perception')
            
        # Destination: top of the pedestal.
        dest = place_on(pedestal, fetched_block)
        
        # Pick the block for the destination.
        held, why = pick_for(r, fetched_block, dest)
        if why:
            return s.fail(why)
            
        # Place it on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        current_lid = sc.find('lid')
        if current_lid is None:
            return s.fail('perception')
            
        # The closed position is the original position of the knob.
        place_closed = place_at(original_knob_pos, z=current_lid.top)
        
        held, why = pick_for(r, current_lid, place_closed)
        if why:
            return s.fail(why)
        
        # Move the lid back along the rails.
        tcp_closed = held.tcp_for(place_closed)
        r.move_line(tcp_closed, R=held.plan.R, T=2.0)
        # Release and rise.
        let_go(r, held, up=0.03)
        
        s.note(closed_pos=original_knob_pos)

    return None

