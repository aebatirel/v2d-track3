from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at the bottom, middle-sized in the middle, narrowest on top.

    Strategy:
    1. Identify and sort blocks by width: B_wide, B_mid, B_narrow.
    2. Move the widest block to a safe, reachable central position (0.16, 0.0) and align it.
    3. Stack the middle block on the widest block, aligning it with the same axis.
    4. Stack the narrowest block on the middle block, aligning it.
    
    Improvements:
    - Increased `close_s` to 0.8 for a firmer grip on wooden surfaces.
    - Tightened `track_max` to 0.005 to catch slippage early during the lift.
    - Added `orient=('axis', 0.0)` to all blocks to ensure a consistent, stable tower alignment.
    - Used `relax=True` in `put` for upper blocks to avoid knocking the tower over upon release.
    - Reduced `v_descent` to 0.005 m/s for maximum stability during placement.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width (descending): B_wide, B_mid, B_narrow
        blocks.sort(key=lambda b: b.width, reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Store original block heights (relative to table)
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Configuration settings
    grip_squeeze = 0.8       # Firmer grip for wooden blocks
    track_tolerance = 0.005  # Stricter tracking to prevent 'dropped'
    safe_center = (0.16, 0.0) # Optimized central workspace position
    clearance = 0.03         # Moderate clearance for safety
    v_descent = 0.005        # Very slow descent for stability
    common_orient = ('axis', 0.0) # Keep blocks aligned with x-axis

    # Phase 2: Establish the base (Widest Block)
    with step(r, 'place_wide_base') as s:
        dest_wide = place_at(safe_center, z=0.0, hover=0.05, 
                             orient=common_orient, descent_speed=v_descent)
        
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update B_wide's state for the next block's placement
        B_wide.center = safe_center
        # B_wide.top remains the height of the block

    # Phase 3: Stack the medium block
    with step(r, 'place_mid') as s:
        dest_mid = place_on(B_wide, B_mid, clear_over=clearance, 
                            orient=common_orient, descent_speed=v_descent)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_mid is None:
            return s.fail(why)
        
        # relax=True reduces force before opening the gripper
        why = put(r, held_mid, dest_mid, relax=True)
        if why:
            return s.fail(why)
        
        # Update B_mid's properties so it can act as the base for the narrow block
        B_mid.center = safe_center
        B_mid.top = h_wide + h_mid

    # Phase 4: Stack the narrowest block
    with step(r, 'place_narrow') as s:
        dest_narrow = place_on(B_mid, B_narrow, clear_over=clearance, 
                               orient=common_orient, descent_speed=v_descent)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', 
                                    close_s=grip_squeeze, track_max=track_tolerance)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow, relax=True)
        if why:
            return s.fail(why)

    return None

