from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at bottom, middle-sized in the middle, and narrowest on top.
    
    Strategy:
    1. Initial perception to identify and sort blocks by size.
    2. Stack the middle block on the widest block.
    3. Re-perceive the scene to find the top of the current tower (the Mid block) 
       and the narrowest block.
    4. Stack the narrowest block on top of the Mid block.
    
    We use a tight grip (close_s=0.2) and slow descent for stability.
    """
    
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        # Blocks should be identified as 'block' by the library.
        blocks = sc.all('block')
        if len(blocks) != 3:
            # Fallback: treat all detected parts as potential blocks and sort by size.
            blocks = sc.parts
            if len(blocks) != 3:
                return s.fail('perception')
        
        # Sort by radius (descending) to identify Wide, Mid, and Narrow blocks.
        # radius is half the width for square blocks.
        blocks.sort(key=lambda p: p.radius, reverse=True)
        b_wide = blocks[0]
        b_mid = blocks[1]
        b_narrow = blocks[2]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Stack Middle Block on Widest Block
    with step(r, 'stack_mid_on_wide') as s:
        # Goal: Middle block centered on Wide block.
        # descent_speed=0.01 is slow and stable.
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        # Use a tighter grip (close_s=0.2) to prevent the block from slipping during carry.
        # check_before_lift ensures the gripper has a hold before moving.
        held_mid, why = pick_for(r, b_mid, dest_mid, close_s=0.2, check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
            
        # Put the block down and wait for it to settle.
        why = put(r, held_mid, dest_mid, wait=0.5)
        if why:
            return s.fail(why)

    # Phase 3: Update Perception to find the Tower Top and Narrowest Block
    with step(r, 'update_look') as s:
        sc = see(r)
        
        # The tower is located where the wide block was.
        # We look for all parts near the original center of the wide block.
        tower_parts = [
            p for p in sc.parts 
            if np.linalg.norm(np.array(p.center) - np.array(b_wide.center)) < 0.06
        ]
        
        if not tower_parts:
            return s.fail('perception')
        
        # The top of the tower is the part with the maximum height (the Mid block).
        b_tower_top = max(tower_parts, key=lambda p: p.top)
        
        # The narrowest block is the part not associated with the tower.
        others = [p for p in sc.parts if p not in tower_parts]
        if not others:
            # If the camera merged the narrow block into the tower (unlikely), 
            # we filter by radius from all parts.
            others = [p for p in sc.parts if p is not b_tower_top]
            
        if not others:
            return s.fail('perception')
        
        # Narrowest block is the smallest remaining part.
        b_narrow_upd = min(others, key=lambda p: p.radius)
        s.note(tower_top_center=b_tower_top.center, narrow_center=b_narrow_upd.center)

    # Phase 4: Stack Narrowest Block on Middle Block (Tower Top)
    with step(r, 'stack_narrow_on_mid') as s:
        # Goal: Narrow block centered on the top of the current tower.
        dest_narrow = place_on(b_tower_top, b_narrow_upd, descent_speed=0.01)
        
        # Use a tight grip for the narrow block as well.
        held_narrow, why = pick_for(r, b_narrow_upd, dest_narrow, close_s=0.2, check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=0.5)
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'final_check') as s:
        sc_final = see(r)
        s.note(final_parts_count=len(sc_final.parts))

    return None

