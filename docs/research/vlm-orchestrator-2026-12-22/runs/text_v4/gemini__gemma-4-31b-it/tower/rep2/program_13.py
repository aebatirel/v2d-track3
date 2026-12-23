from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at the bottom, middle-sized in the middle, narrowest on top.

    Strategy:
    1. Identify the blocks and sort them by their width to establish the stacking order.
    2. Move the widest block to a stable, reachable center (0.18, 0.0).
    3. Stack the medium block on the widest block.
    4. Stack the narrowest block on the medium block.

    Key Adjustments:
    - Descent Speed: Increased v_descent to 0.015 m/s to avoid TimeoutErrors.
    - Grip Stability: Used close_s=0.7 and check_before_lift=True. A squeeze of 0.8 in 
      previous runs may have caused 'popping' or slips; 0.7 is typically more stable.
    - Height Tracking: Manually updated the .top attribute of blocks as they are stacked
      to ensure subsequent 'place_on' calls target the correct absolute Z coordinate.
    - Workspace: Used safe_center=(0.18, 0.0), which is well within the robot's 
      optimal reach (12-25 cm).
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width (descending) to identify Wide, Mid, Narrow
        # Use max(width, length) to be robust to orientation
        blocks.sort(key=lambda b: max(b.width, b.length), reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Record individual heights for additive stacking
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Constants
    grip_squeeze = 0.7       # Balanced squeeze to prevent slips without ejecting the part
    track_tolerance = 0.006  # Standard tracking tolerance
    safe_center = (0.18, 0.0) # Highly reachable center point
    v_descent = 0.015        # Faster descent to prevent simulation timeout
    common_orient = ('axis', 0.0) # Align all blocks to the same azimuth

    # Phase 2: Place the Widest Block (The Base)
    with step(r, 'place_wide_base') as s:
        dest_wide = place_at(safe_center, z=0.0, hover=0.05, 
                             orient=common_orient, descent_speed=v_descent)
        
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update wide block state to act as a base for the next block
        B_wide.center = safe_center
        # B_wide.top is absolute height from table

    # Phase 3: Stack the Medium Block
    with step(r, 'place_mid') as s:
        # place_on handles the target height based on B_wide.top
        dest_mid = place_on(B_wide, B_mid, clear_over=0.03, 
                            orient=common_orient, descent_speed=v_descent)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
        
        # relax=True prevents pushing the base block and causing a topple
        why = put(r, held_mid, dest_mid, relax=True)
        if why:
            return s.fail(why)
        
        # Update B_mid state: center is now the tower center, and top is additive
        B_mid.center = safe_center
        B_mid.top = h_wide + h_mid

    # Phase 4: Stack the Narrowest Block
    with step(r, 'place_narrow') as s:
        # place_on handles the target height based on the updated B_mid.top
        dest_narrow = place_on(B_mid, B_narrow, clear_over=0.03, 
                               orient=common_orient, descent_speed=v_descent)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', 
                                    close_s=grip_squeeze, track_max=track_tolerance, 
                                    check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow, relax=True)
        if why:
            return s.fail(why)

    return None
