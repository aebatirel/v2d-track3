from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at the bottom, middle-sized in the middle, narrowest on top.

    Strategy:
    1. Identify blocks and sort by dimensions to determine the stacking order.
    2. Move the widest block to a consistent, reachable central position.
    3. Stack the medium block on the widest block.
    4. Stack the narrowest block on the medium block.
    
    Improvements for Stability:
    - Gripping: Increased 'close_s' to 0.8 for a tighter hold to prevent slipping (the 'dropped' failure).
    - Tracking: Restored 'track_max' to 0.006 to ensure the robot detects missed grasps reliably.
    - Movement: Kept very slow descent speed (0.005 m/s) and 'relax=True' to avoid toppling the tower.
    - Workspace: Adjusted 'safe_center' to (0.18, 0.0) to ensure better reachability for the wrist.
    - Logic: Explicitly updating the absolute height (.top) of the blocks as they are stacked.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by their larger horizontal dimension (square face) in descending order
        blocks.sort(key=lambda b: max(b.width, b.length), reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Store initial heights for relative calculations
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Robot and Task constants
    grip_squeeze = 0.8       # Tighter squeeze to prevent the block from slipping during carry
    track_tolerance = 0.006  # Standard tolerance to catch grasp misses early
    safe_center = (0.18, 0.0) # Central, highly reachable point in the workspace
    clearance = 0.03         # Hover height above blocks
    v_descent = 0.005        # Slow descent to maintain tower balance
    common_orient = ('axis', 0.0) # All blocks aligned to the x-axis

    # Phase 2: Base - Place the Widest Block
    with step(r, 'place_wide_base') as s:
        dest_wide = place_at(safe_center, z=0.0, hover=0.05, 
                             orient=common_orient, descent_speed=v_descent)
        
        # Use mid-height grasp and verify hold before lifting
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update the wide block's state to serve as the foundation
        B_wide.center = safe_center
        # B_wide.top is already its actual height

    # Phase 3: Mid - Stack the Medium Block
    with step(r, 'place_mid') as s:
        # Place B_mid on top of B_wide
        dest_mid = place_on(B_wide, B_mid, clear_over=clearance, 
                            orient=common_orient, descent_speed=v_descent)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
        
        # Use relax=True to ensure we don't push the block down or tilt it during release
        why = put(r, held_mid, dest_mid, relax=True)
        if why:
            return s.fail(why)
        
        # Update B_mid's state: it is now the foundation for the top block.
        # Its center is the same as the wide block, and its top is the sum of the two heights.
        B_mid.center = safe_center
        B_mid.top = h_wide + h_mid

    # Phase 4: Top - Stack the Narrowest Block
    with step(r, 'place_narrow') as s:
        # Place B_narrow on top of B_mid (which is resting on B_wide)
        dest_narrow = place_on(B_mid, B_narrow, clear_over=clearance, 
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

