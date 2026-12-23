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
    
    Stability Adjustments:
    - Use a small 'close_s' (0.01m) to ensure a firm grip on the blocks.
    - Use slow descent_speed (0.01m/s) and wait time (0.5s) for stability.
    - Robust tower-top detection by finding the tallest object that isn't the smallest block.
    """
    
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        # Ensure the arm is folded out of the way for the camera
        r.home()
        sc = see(r)
        
        # Identify the blocks. Try 'block' kind first, then fall back to any part.
        blocks = sc.all('block')
        if len(blocks) != 3:
            blocks = sc.parts
            if len(blocks) != 3:
                return s.fail('perception')
        
        # Sort blocks by radius descending: [Wide, Mid, Narrow]
        # Radius for a square block is half its width.
        blocks.sort(key=lambda p: p.radius, reverse=True)
        b_wide = blocks[0]
        b_mid = blocks[1]
        b_narrow = blocks[2]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Stack Middle Block on Widest Block
    with step(r, 'stack_mid_on_wide') as s:
        # Target: Middle block centered on Wide block.
        # Reference point (bottom center) of b_mid goes to b_wide.top.
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        # Use close_s=0.01 to ensure the gripper squeezes firmly.
        # track_max=0.01 provides slightly more leniency during the lift to avoid 'dropped' on noise.
        held_mid, why = pick_for(r, b_mid, dest_mid, close_s=0.01, check_before_lift=True, track_max=0.01)
        if held_mid is None:
            return s.fail(why)
            
        # Put the block down and wait for it to settle.
        why = put(r, held_mid, dest_mid, wait=0.5)
        if why:
            return s.fail(why)

    # Phase 3: Update Perception to find Tower Top and Narrowest Block
    with step(r, 'update_look') as s:
        sc = see(r)
        
        if len(sc.parts) < 2:
            return s.fail('perception')
        
        # Robust identification:
        # 1. The narrowest block is the one with the smallest radius.
        all_parts = sorted(sc.parts, key=lambda p: p.radius)
        b_narrow_upd = all_parts[0]
        
        # 2. The tower top is the object with the highest top surface, excluding the narrow block.
        others = [p for p in sc.parts if p is not b_narrow_upd]
        if not others:
            return s.fail('perception')
            
        b_tower_top = max(others, key=lambda p: p.top)
        s.note(tower_top_center=b_tower_top.center, narrow_center=b_narrow_upd.center)

    # Phase 4: Stack Narrowest Block on Middle Block (Tower Top)
    with step(r, 'stack_narrow_on_mid') as s:
        # Target: Narrow block centered on the current tower top.
        dest_narrow = place_on(b_tower_top, b_narrow_upd, descent_speed=0.01)
        
        # Again, a firm grip for the smallest block.
        held_narrow, why = pick_for(r, b_narrow_upd, dest_narrow, close_s=0.01, check_before_lift=True, track_max=0.01)
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=0.5)
        if why:
            return s.fail(why)

    # Final check to confirm the tower is seen.
    with step(r, 'final_verify') as s:
        sc_final = see(r)
        s.note(final_parts_count=len(sc_final.parts))

    return None

