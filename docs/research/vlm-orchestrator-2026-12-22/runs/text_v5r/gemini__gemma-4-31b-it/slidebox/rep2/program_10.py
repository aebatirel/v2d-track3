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
        
        # The pedestal is a block. At the start, only the pedestal is visible.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        # The pedestal is the block. (The box might be a block, but we prioritize the smallest)
        pedestal = min(all_blocks, key=lambda b: b.length)
        
        if lid is None:
            return s.fail('perception')

        # Determine slide direction: from the center of the lid's plate to the knob.
        # lid.center is the knob's center.
        knob_xy = np.array(lid.center)
        # The mean of the lid's points is a good approximation for the plate's center.
        plate_center = np.mean(lid.P, axis=0)[:2]
        
        slide_vec = knob_xy - plate_center
        slide_dir = slide_vec / np.linalg.norm(slide_vec)
        
        # Store original knob position for closing.
        original_knob_xy = knob_xy.copy()
        s.note(slide_dir=slide_dir, knob_xy=original_knob_xy)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out ~8cm.
        open_knob_xy = original_knob_xy + slide_dir * 0.082
        
        # To avoid 'later_unreachable' failures, we define the target place for the open position.
        # We use a low hover height to avoid robot reach limits near the base.
        open_place = place_at(open_knob_xy, z=lid.top, hover=lid.top + 0.02)
        
        # pick_for plans a grasp that is reachable at the current position AND the target place.
        held, why = pick_for(r, lid, open_place)
        if why:
            return s.fail(why)
        
        # We must slide the lid linearly to keep it on the rails.
        # We move to the open_place's TCP position.
        target_tcp = held.tcp_for(open_place)
        r.move_line(target_tcp, R=held.plan.R, T=2.0)
        
        # Release the knob.
        let_go(r, held, up=0.03)
        s.note(open_xy=open_knob_xy)

    # Phase 3: Fetch the block and place it on the pedestal
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Now the block inside the box should be visible.
        all_blocks = sc.all('block')
        
        # The target block is the one that isn't the pedestal.
        # (The box might also be seen as a block; target block is the smallest)
        block_candidates = [b for b in all_blocks if b.id != pedestal.id]
        if not block_candidates:
            return s.fail('perception')
        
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
            
        # The closed position is where we started.
        closed_place = place_at(original_knob_xy, z=current_lid.top, hover=current_lid.top + 0.02)
        
        # Pick the knob at its current open position, ensuring reachability for closing.
        held, why = pick_for(r, current_lid, closed_place)
        if why:
            return s.fail(why)
            
        # Move linearly back to the closed position.
        target_tcp = held.tcp_for(closed_place)
        r.move_line(target_tcp, R=held.plan.R, T=2.0)
        
        # Release.
        let_go(r, held, up=0.03)
        s.note(closed_xy=original_knob_xy)

    return None

