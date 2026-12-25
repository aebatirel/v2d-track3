from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    
    Strategy:
    1. Identify the knob, the box (block the knob is on), and the pedestal.
    2. Open the lid: Since the 'slide' primitive depends on 'protrusions' which
       often return empty for top-mounted knobs on flush lids, we use the 
       lower-level 'pick' and 'move_line' to pull the knob.
    3. Remove the block: Find the block revealed inside the box and place it on the pedestal.
    4. Close the lid: Pick the knob and move it back to the closed position.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The box is the block the knob sits on.
        box = knob.on
        if box is None:
            # Backup: Find the largest block nearest to the knob.
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            box = sorted(all_blocks, key=lambda p: p.length, reverse=True)[0]
            
        # The pedestal is the other block on the table.
        # It's typically the smallest block visible at the start.
        all_blocks = sc.all('block')
        others = [p for p in all_blocks if p.id != box.id]
        if not others:
            return s.fail('perception')
        pedestal = sorted(others, key=lambda p: p.length)[0]

    # Calculate the sliding direction: from box center to knob center.
    # The lid slides out over the end where the knob is.
    slide_dir = np.array(knob.center) - np.array(box.center)
    slide_dir = slide_dir / np.linalg.norm(slide_dir)

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # Pick the knob using the lower-level pick primitive.
        held_knob = pick(r, knob, retries=2)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Pull the knob in the slide direction.
        # Lid slides out ~8cm; 9cm is a safe distance.
        current_tcp = r.tcp()
        target_tcp = current_tcp + slide_dir * 0.09
        
        r.move_line(target_tcp, current_tcp.R, T=2.0)
        let_go(r, held_knob)

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        # Look again to find the block inside the box.
        sc = see(r)
        # The target block is the one that is not the pedestal and not the box.
        all_blocks_now = sc.all('block')
        
        # We filter out the box and the pedestal.
        # The box's id remains the same. The pedestal's id remains the same.
        candidates = [p for p in all_blocks_now if p.id != box.id and p.id != pedestal.id]
        if not candidates:
            # Try one more look if the block wasn't immediately seen.
            sc = see(r)
            all_blocks_now = sc.all('block')
            candidates = [p for p in all_blocks_now if p.id != box.id and p.id != pedestal.id]
            if not candidates:
                return s.fail('perception')
        
        # The target block is the one of the remaining blocks.
        target_block = candidates[0]
        
        # Update reference for pedestal in the current scene.
        ped_now = sc.get(pedestal)
        if ped_now is None:
            ped_now = sc.find('block', near=pedestal.center)
            if ped_now is None:
                return s.fail('perception')

        # Plan and execute the move to the pedestal.
        dest_ped = place_on(ped_now, target_block)
        
        held_b, why = pick_for(r, target_block, dest_ped, at='mid', retries=2)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        # Refresh perception to find the knob again.
        sc_final = see(r)
        knob_final = sc_final.find('knob')
        if knob_final is None:
            return s.fail('perception')
            
        held_knob_final = pick(r, knob_final, retries=2)
        if held_knob_final is None:
            return s.fail('grasp_miss')
        
        # Push the knob back in the opposite direction.
        current_tcp = r.tcp()
        # Push back slightly more than the open distance to ensure it's closed.
        target_tcp = current_tcp - slide_dir * 0.10
        
        r.move_line(target_tcp, current_tcp.R, T=2.0)
        let_go(r, held_knob_final)

    return None

