from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at the bottom, middle-sized in the middle, narrowest on top.

    Strategy:
    1. Identify and sort blocks by their larger horizontal dimension to ensure correct size order.
    2. Move the widest block to a stable, central position in the workspace.
    3. Stack the middle block on the widest block.
    4. Stack the narrowest block on the middle block.
    
    Technical Choices:
    - Sorting: Using max(width, length) because 'width' in see() might refer to the smaller axis.
    - Grip: Using moderate squeeze (close_s=0.7) and a relaxed track_max (0.01) to handle 
      wooden friction and slight perception offsets without triggering excessive 'grasp_miss'.
    - Stability: Slow descent speed (0.005 m/s) and relax=True upon release to prevent 
      knocking over the tower.
    - Alignment: Fixing the orientation of all blocks along the x-axis (azimuth 0.0).
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by their top-face dimensions (descending)
        # max(width, length) ensures we get the actual size of the square face.
        blocks.sort(key=lambda b: max(b.width, b.length), reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Record Heights relative to the table for later reference
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Robot and Task constants
    grip_squeeze = 0.7       # Moderate squeeze for wooden surfaces
    track_tolerance = 0.01   # Permissive tracking for hobby arm accuracy
    safe_center = (0.16, 0.0) # Central, reachable workspace area
    clearance = 0.03         # Height above base during carry
    v_descent = 0.005        # Very slow descent for stacking stability
    common_orient = ('axis', 0.0) # Align square faces with the x-axis

    # Phase 2: Base - Place the Widest Block
    with step(r, 'place_wide_base') as s:
        dest_wide = place_at(safe_center, z=0.0, hover=0.05, 
                             orient=common_orient, descent_speed=v_descent)
        
        # check_before_lift ensures the block is actually held before moving
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update reference state for the next block's placing
        B_wide.center = safe_center
        # B_wide.top remains the block's own height

    # Phase 3: Mid - Stack the Medium Block
    with step(r, 'place_mid') as s:
        # place_on uses B_wide's updated center and top
        dest_mid = place_on(B_wide, B_mid, clear_over=clearance, 
                            orient=common_orient, descent_speed=v_descent)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
        
        # Use relax=True to stop pushing before opening the gripper
        why = put(r, held_mid, dest_mid, relax=True)
        if why:
            return s.fail(why)
        
        # Update B_mid's state to serve as the base for the final block
        B_mid.center = safe_center
        B_mid.top = h_wide + h_mid

    # Phase 4: Top - Stack the Narrowest Block
    with step(r, 'place_narrow') as s:
        # place_on uses B_mid's updated center and accumulated top height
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
