from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    """

    # Phase 1: Identify the scene
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        pedestal = sc.find('block')  # Initially, only the pedestal block is visible
        
        if lid is None or pedestal is None:
            # The pedestal is always a block. The box might be a tray or block.
            # If multiple blocks are seen, the smallest is the pedestal.
            all_blocks = sc.all('block')
            if len(all_blocks) >= 1:
                pedestal = min(all_blocks, key=lambda b: b.length)
            else:
                return s.fail('perception')
            
            if lid is None:
                return s.fail('perception')

        # Determine slide direction: from the center of the lid's plate to the knob.
        # lid.center is the knob's center.
        knob_xy = np.array(lid.center)
        # The mean of the lid's points is a good approximation for the plate's center.
        plate_center = np.mean(lid.P, axis=0)[:2]
        
        slide_vec = knob_xy - plate_center
        slide_dir = slide_vec / np.linalg.norm(slide_vec)
        
        # Store the original knob position for closing later.
        original_knob_xy = knob_xy.copy()
        s.note(slide_dir=slide_dir, knob_xy=original_knob_xy)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # To avoid 'later_unreachable' errors, we pick the knob using a place 
        # at its current position. This ensures a reachable top-down grasp.
        pick_place = place_at(original_knob_xy, z=lid.top)
        held, why = pick_for(r, lid, pick_place)
        if why:
            return s.fail(why)
        
        # Slide out approx 8cm.
        open_xy = original_knob_xy + slide_dir * 0.082
        open_place = place_at(open_xy, z=lid.top)
        
        # Move linearly to maintain the slide along the rails.
        target_tcp = held.tcp_for(open_place)
        r.move_line(target_tcp, R=held.plan.R, T=2.0)
        
        # Release the knob.
        let_go(r, held, up=0.03)
        s.note(open_xy=open_xy)

    # Phase 3: Fetch the block and place it on the pedestal
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Now the block inside the box should be visible.
        # It's a block that is not the pedestal and not the box.
        all_blocks = sc.all('block')
        # Filter out the pedestal (smallest block seen at start).
        # The box might be seen as a 'block' or 'tray'.
        block_candidates = [b for b in all_blocks if b.id != pedestal.id]
        
        # If the box is also a 'block', it will be much larger than the target block.
        if not block_candidates:
            return s.fail('perception')
        
        # Target block is the smallest of the candidates (the box is large).
        target_block = min(block_candidates, key=lambda b: b.length)
            
        # Place target block on the pedestal.
        dest = place_on(pedestal, target_block)
        
        held, why = pick_for(r, target_block, dest)
        if why:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        current_lid = sc.find('lid')
        if current_lid is None:
            return s.fail('perception')
            
        # Pick the knob at its current open position.
        # Since we don't know exactly where it ended up, use its current center.
        curr_knob_xy = np.array(current_lid.center)
        pick_place = place_at(curr_knob_xy, z=current_lid.top)
        
        held, why = pick_for(r, current_lid, pick_place)
        if why:
            return s.fail(why)
            
        # Slide back to the original closed position.
        close_place = place_at(original_knob_xy, z=current_lid.top)
        target_tcp = held.tcp_for(close_place)
        
        r.move_line(target_tcp, R=held.plan.R, T=2.0)
        
        # Release.
        let_go(r, held, up=0.03)
        s.note(closed_xy=original_knob_xy)

    return None

