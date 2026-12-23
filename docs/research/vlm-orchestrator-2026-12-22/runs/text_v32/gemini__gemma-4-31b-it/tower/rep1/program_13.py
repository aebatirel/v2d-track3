from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle, Narrowest (top).

    Strategy:
    1. Robust Identification: Sort all detected parts by radius to identify Wide, Mid, and Narrow blocks, 
       regardless of whether they are classified as 'block' or 'tray'.
    2. Base Stability: Move the widest block to a central, highly reachable position ([0.15, 0.0]) first.
    3. Firm Grip: Use a tighter 'close_s' (0.1) to prevent wooden blocks from slipping ('dropped' failure).
    4. Dynamic Updates: Re-scan the scene after every placement. Use spatial filtering (distance from [0.15, 0.0]) 
       to distinguish the growing tower from the remaining blocks on the table.
    5. Slow and Steady: Use a very slow descent speed and longer wait times to ensure the tower remains stable.
    """

    TOWER_XY = [0.15, 0.0]
    GRIP_CLOSE = 0.1  # Tighter grip for wooden blocks to prevent drops
    DESCENT_SPEED = 0.01
    WAIT_TIME = 0.8

    # Phase 1: Setup Base (Widest Block)
    with step(r, 'setup_base') as s:
        r.home()
        sc = see(r)
        # Identify blocks by radius (descending: Wide, Mid, Narrow)
        all_parts = sorted(sc.parts, key=lambda p: p.radius, reverse=True)
        if len(all_parts) < 3:
            return s.fail('perception')
        
        b_wide = all_parts[0]
        dest_wide = place_at(TOWER_XY, z=0.0, descent_speed=DESCENT_SPEED)
        
        held_wide, why = pick_for(
            r, b_wide, dest_wide, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_wide is None:
            return s.fail(why)
            
        why = put(r, held_wide, dest_wide, wait=WAIT_TIME)
        if why:
            return s.fail(why)

    # Phase 2: Stack Middle Block on Wide Block
    with step(r, 'stack_mid') as s:
        r.home()
        sc = see(r)
        # Re-identify parts. The widest is now at TOWER_XY.
        all_parts = sorted(sc.parts, key=lambda p: p.radius, reverse=True)
        if len(all_parts) < 2:
            # We need at least the tower base and the middle block
            return s.fail('perception')
        
        # The tower base is the part nearest to the target center
        tower_base = sc.find(near=TOWER_XY, within=0.05)
        if tower_base is None:
            return s.fail('perception')
        
        # The middle block is the largest part that is NOT the tower base
        remaining = [p for p in sc.parts if p is not tower_base]
        if not remaining:
            return s.fail('perception')
        b_mid = max(remaining, key=lambda p: p.radius)
        
        dest_mid = place_on(tower_base, b_mid, descent_speed=DESCENT_SPEED)
        
        held_mid, why = pick_for(
            r, b_mid, dest_mid, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_mid is None:
            return s.fail(why)
            
        why = put(r, held_mid, dest_mid, wait=WAIT_TIME)
        if why:
            return s.fail(why)

    # Phase 3: Stack Narrowest Block on Top
    with step(r, 'stack_narrow') as s:
        r.home()
        sc = see(r)
        
        # The tower top is the part nearest to TOWER_XY with the highest top surface
        tower_parts = [p for p in sc.parts if np.linalg.norm(np.array(p.center) - np.array(TOWER_XY)) < 0.05]
        if not tower_parts:
            return s.fail('perception')
        b_tower_top = max(tower_parts, key=lambda p: p.top)
        
        # The narrowest block is the one not part of the tower
        b_narrow = None
        for p in sc.parts:
            if np.linalg.norm(np.array(p.center) - np.array(TOWER_XY)) > 0.05:
                b_narrow = p
                break
        
        if b_narrow is None:
            return s.fail('perception')
        
        dest_narrow = place_on(b_tower_top, b_narrow, descent_speed=DESCENT_SPEED)
        
        held_narrow, why = pick_for(
            r, b_narrow, dest_narrow, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=WAIT_TIME)
        if why:
            return s.fail(why)

    # Final clear of the workspace
    with step(r, 'final_clear') as s:
        r.home()

    return None
