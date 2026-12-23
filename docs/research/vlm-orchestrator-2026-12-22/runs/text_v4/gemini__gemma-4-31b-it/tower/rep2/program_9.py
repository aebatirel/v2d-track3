from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at the bottom, middle-sized in the middle, narrowest on top.

    Strategy:
    1. Identify and sort blocks by width: B_wide, B_mid, B_narrow.
    2. Move the widest block to a safe, reachable central position (0.16, 0.0).
       Moving the tower slightly closer to the base often improves wrist 
       reachability as the tower height increases.
    3. Stack the middle block on the widest block.
    4. Stack the narrowest block on the middle block.
    
    Improvements from previous attempts:
    - Increased `close_s` to 0.7 to ensure a firmer grip on wooden blocks.
    - Reduced `clear_over` to 0.02 to keep the trajectory lower and avoid joint limits.
    - Shifted the tower center to (0.16, 0.0) for better kinematic reach.
    - Set `track_max` to 0.01 to be slightly more lenient during the lift phase.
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
        
        # Store original block heights (as they lie on the table)
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Configuration settings
    grip_squeeze = 0.7       # Firm grip to prevent 'dropped' failures
    track_tolerance = 0.01   # Tolerance for grasp tracking
    safe_center = (0.16, 0.0) # Central workspace position, optimized for height
    clearance = 0.02         # Lower hover clearance to avoid joint limits
    v_descent = 0.01         # Slow, controlled descent for stacking stability

    # Phase 2: Establish the base (Widest Block)
    with step(r, 'place_wide_base') as s:
        # Position the widest block at the target center
        dest_wide = place_at(safe_center, z=0.0, hover=0.05, descent_speed=v_descent)
        
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update B_wide's state to reflect its new position
        B_wide.center = safe_center
        # B_wide.top is the height of the first block

    # Phase 3: Stack the medium block
    with step(r, 'place_mid') as s:
        # place_on targets the center of B_wide and sets height to B_wide.top
        dest_mid = place_on(B_wide, B_mid, clear_over=clearance, descent_speed=v_descent)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid's properties so it can act as the base for the narrow block
        B_mid.center = B_wide.center
        B_mid.top = h_wide + h_mid

    # Phase 4: Stack the narrowest block
    with step(r, 'place_narrow') as s:
        # Now B_mid is the base for the narrowest block
        dest_narrow = place_on(B_mid, B_narrow, clear_over=clearance, descent_speed=v_descent)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', 
                                    close_s=grip_squeeze, track_max=track_tolerance)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None
