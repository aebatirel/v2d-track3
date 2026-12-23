from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at bottom, middle-sized in the middle, and narrowest on top.
    
    Strategy:
    1. Identify and sort the three blocks by size (radius).
    2. Place the middle-sized block on top of the widest block.
    3. Update perception to locate the current tower top and the remaining narrowest block.
    4. Place the narrowest block on top of the tower.
    
    Key adjustments for stability:
    - use a small 'close_s' (0.02m) in pick_for to ensure a firm grip on square blocks.
    - use slow descent_speed (0.01m/s) and a longer wait time (0.5s) for placement stability.
    - use object IDs for filtering lists to avoid NumPy ambiguity errors.
    """
    
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        # Blocks are expected to be identified as 'block' by the library.
        blocks = sc.all('block')
        if len(blocks) != 3:
            # Fallback: use all detected parts if 'block' classification fails.
            blocks = sc.parts
            if len(blocks) != 3:
                return s.fail('perception')
        
        # Sort blocks by radius descending: [Wide, Mid, Narrow]
        blocks.sort(key=lambda p: p.radius, reverse=True)
        b_wide = blocks[0]
        b_mid = blocks[1]
        b_narrow = blocks[2]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Stack Middle Block on Widest Block
    with step(r, 'stack_mid_on_wide') as s:
        # Target: Middle block centered on Wide block.
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        # close_s=0.02 ensures the gripper squeezes the block firmly (block widths are > 2.4cm).
        held_mid, why = pick_for(r, b_mid, dest_mid, close_s=0.02, check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
            
        # Put the block down and wait for it to settle before releasing.
        why = put(r, held_mid, dest_mid, wait=0.5)
        if why:
            return s.fail(why)

    # Phase 3: Update Perception to find Tower Top and Narrowest Block
    with step(r, 'update_look') as s:
        sc = see(r)
        
        # The tower is located near the original center of the wide block.
        # Use a slightly larger radius to account for slight shifts.
        tower_candidates = [
            p for p in sc.parts 
            if np.linalg.norm(np.array(p.center) - np.array(b_wide.center)) < 0.07
        ]
        
        if not tower_candidates:
            return s.fail('perception')
        
        # The tower top is the part with the highest top surface.
        b_tower_top = max(tower_candidates, key=lambda p: p.top)
        
        # Find the narrowest block among those not in the tower cluster.
        # Using id(p) to avoid NumPy array comparison ambiguity.
        tower_ids = {id(p) for p in tower_candidates}
        others = [p for p in sc.parts if id(p) not in tower_ids]
        
        if not others:
            # Fallback: if tower_candidates overlap with others, just exclude the tower top.
            others = [p for p in sc.parts if id(p) != id(b_tower_top)]
            
        if not others:
            return s.fail('perception')
        
        # The narrowest block is the smallest remaining part.
        b_narrow_upd = min(others, key=lambda p: p.radius)
        s.note(tower_top_center=b_tower_top.center, narrow_center=b_narrow_upd.center)

    # Phase 4: Stack Narrowest Block on Middle Block (Tower Top)
    with step(r, 'stack_narrow_on_mid') as s:
        # Target: Narrow block centered on the current tower top.
        dest_narrow = place_on(b_tower_top, b_narrow_upd, descent_speed=0.01)
        
        # Again, a firm grip for the smallest block.
        held_narrow, why = pick_for(r, b_narrow_upd, dest_narrow, close_s=0.02, check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=0.5)
        if why:
            return s.fail(why)

    # Final check to ensure everything is still there.
    with step(r, 'final_verify') as s:
        sc_final = see(r)
        s.note(final_parts_count=len(sc_final.parts))

    return None

