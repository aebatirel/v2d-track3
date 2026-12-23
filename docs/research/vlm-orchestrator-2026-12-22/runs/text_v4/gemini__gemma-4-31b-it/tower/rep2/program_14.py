from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at the bottom, middle-sized in the middle, narrowest on top.

    Strategy:
    1. Identify the blocks and sort them by their width to establish the stacking order.
    2. Move the widest block to a stable, reachable center.
    3. Stack the medium block on the widest block.
    4. Stack the narrowest block on the medium block.

    Key Improvements based on previous failures:
    - Workspace: Shifted safe_center to (0.17, 0.0) to reduce IK strain and 'move_warning' issues,
      which often lead to toppling or unreachable errors.
    - Grip Stability: Increased close_s to 0.8 for a firmer grasp to reduce 'dropped' events,
      while avoiding overly high values (e.g. 0.9+) that might cause the part to pop out.
    - Descent Speed: Slightly reduced v_descent to 0.01 m/s to ensure a gentler placement
      and reduce the chance of toppling the tower.
    - Height Tracking: Maintaining absolute Z coordinate for the top of each block
      to provide an accurate target for the subsequent 'place_on' call.
    """

    # Ensure robot is in a known state for the first look
    r.home()

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            # Sometimes a second look helps if the first was slightly occluded
            # though we must keep the arm folded.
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
    grip_squeeze = 0.8       # Firm grasp to prevent slips
    track_tolerance = 0.006  # Standard tracking tolerance
    safe_center = (0.17, 0.0) # Centered in reach to minimize IK errors (worst_ik_mm)
    v_descent = 0.01         # Slower descent to prevent toppling
    common_orient = ('axis', 0.0) # Align blocks to consistent azimuth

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
        # B_wide.top is the absolute height from the table

    # Phase 3: Stack the Medium Block
    with step(r, 'place_mid') as s:
        # place_on targets B_wide.center and B_wide.top
        dest_mid = place_on(B_wide, B_mid, clear_over=0.03, 
                            orient=common_orient, descent_speed=v_descent)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
        
        # relax=True avoids pushing the base block during release
        why = put(r, held_mid, dest_mid, relax=True)
        if why:
            return s.fail(why)
        
        # Update B_mid state for the next block's place_on
        B_mid.center = safe_center
        B_mid.top = h_wide + h_mid

    # Phase 4: Stack the Narrowest Block
    with step(r, 'place_narrow') as s:
        # place_on targets B_mid.center and B_mid.top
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

