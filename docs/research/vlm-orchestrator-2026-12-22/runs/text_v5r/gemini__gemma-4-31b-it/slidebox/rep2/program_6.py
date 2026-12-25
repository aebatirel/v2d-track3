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
    - The lid is a 'lid' kind, not a 'block', so the 'slide' API (which expects 'block' and 'protrusions') 
      might fail. We use primitives (pick_for, move_line, let_go) to slide the lid.
    - To slide the lid without lifting it high (which might disrupt the rails), we use 
      move_line to a target TCP calculated from a Place.
    - The slide direction is derived from the vector from the lid's center to its knob.
    - We identify the pedestal as the 'block' present at the start.
    - The block to be fetched is the other 'block' found after the lid is opened.
    """

    # Phase 1: Identify scene components
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        # Pedestal is the block seen at the start.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out over the end near the knob.
        knob_center = np.array(lid.knob.center)
        lid_center = np.array(lid.center)
        diff = knob_center - lid_center
        norm_val = np.linalg.norm(diff)
        if norm_val < 1e-4:
            return s.fail('perception')
        normal = diff / norm_val
        
        # Lid opens approx 8cm. We target 9cm to ensure it's fully open.
        open_pos = knob_center + normal * 0.09
        # Use a Place to help pick_for plan a reachable grasp for the open position.
        place_open = place_at(open_pos, z=lid.knob.top)
        
        held, why = pick_for(r, lid, place_open)
        if why:
            return s.fail(why)
        
        # Calculate the TCP position for the open state.
        tcp_open = held.tcp_for(place_open)
        # Move the lid along the rails to the open position.
        r.move_line(tcp_open, R=held.plan.R, T=2.0)
        # Release without the default high lift.
        let_go(r, held, up=0.0)
        
        s.note(open_pos=open_pos)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block that was hidden.
        sc = see(r)
        # The fetched block is the block that isn't the pedestal.
        current_blocks = sc.all('block')
        candidates = [b for b in current_blocks if b.id != pedestal.id]
        
        if not candidates:
            return s.fail('perception')
            
        # Pick the smallest block in case there are multiple (unlikely here).
        fetched_block = min(candidates, key=lambda b: b.length * b.width)
        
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
        # Find the lid again in the current state.
        sc = see(r)
        current_lid = sc.find('lid')
        if current_lid is None:
            return s.fail('perception')
            
        # The closed position of the knob is its original position.
        closed_pos = np.array(lid.knob.center)
        place_closed = place_at(closed_pos, z=current_lid.knob.top)
        
        held, why = pick_for(r, current_lid, place_closed)
        if why:
            return s.fail(why)
        
        # Calculate TCP for the closed state.
        tcp_closed = held.tcp_for(place_closed)
        # Move the lid back along the rails.
        r.move_line(tcp_closed, R=held.plan.R, T=2.0)
        # Release without the default high lift.
        let_go(r, held, up=0.0)
        
        s.note(closed_pos=closed_pos)

    return None

