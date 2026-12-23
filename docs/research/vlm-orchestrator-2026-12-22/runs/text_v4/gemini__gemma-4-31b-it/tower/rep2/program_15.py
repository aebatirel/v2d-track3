from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at the bottom, middle-sized in the middle, narrowest on top.

    Strategy:
    1. Identify blocks and sort them by size (width).
    2. Move the widest block to a safe, centrally reachable position on the table.
    3. Stack the medium block on the widest block, ensuring the target height is absolute.
    4. Stack the narrowest block on the medium block.
    
    Refinements for Stability:
    - Squeeze: Use close_s=0.7 to ensure a firm but not excessive grip.
    - Descent: Use a very slow descent_speed (0.005 m/s) to prevent jarring the tower.
    - Placement: Use relax=True and a slightly longer wait time (0.5s) during release
      to let blocks settle and avoid pulling them as the gripper opens.
    - IK safety: safe_center (0.18, 0.0) is well within the SO-101's optimal reach range.
    """

    # Robot initial state
    r.home()

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            # Retry look if parts are missing
            sc = see(r)
            blocks = sc.all('block')
            if len(blocks) < 3:
                return s.fail('perception')
        
        # Sort blocks by width descending: Wide, Mid, Narrow
        # Use max(width, length) as blocks might be oriented arbitrarily
        blocks.sort(key=lambda b: max(b.width, b.length), reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Absolute heights are needed for stacking
        # For a block on the table, 'top' is its height.
        h_wide_abs = B_wide.top
        h_mid_abs = h_wide_abs + B_mid.top
        h_narrow_abs = h_mid_abs + B_narrow.top
        
        s.note(h_wide=h_wide_abs, h_mid=h_mid_abs, h_narrow=h_narrow_abs)

    # Constants for stability and reachability
    grip_squeeze = 0.7       # Firm grip to reduce 'dropped'
    track_tolerance = 0.006  # Standard tracking tolerance
    safe_center = (0.18, 0.0) # Center of reachable workspace
    v_descent = 0.005         # Very slow descent to prevent 'toppled'
    common_orient = ('axis', 0.0) # Consistent alignment
    release_wait = 0.5        # Extra time for block to settle

    # Phase 2: Place the Widest Block (The Base)
    with step(r, 'place_wide_base') as s:
        dest_wide = place_at(safe_center, z=0.0, hover=0.05, 
                             orient=common_orient, descent_speed=v_descent)
        
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide, wait=release_wait)
        if why:
            return s.fail(why)
        
        # Update object state for subsequent place_on calls
        B_wide.center = safe_center
        B_wide.top = h_wide_abs

    # Phase 3: Stack the Medium Block
    with step(r, 'place_mid') as s:
        # place_on uses base.top as the reference height
        dest_mid = place_on(B_wide, B_mid, clear_over=0.03, 
                            orient=common_orient, descent_speed=v_descent)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance, 
                                 check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
        
        # relax=True is critical for preventing the tower from tilting during release
        why = put(r, held_mid, dest_mid, wait=release_wait, relax=True)
        if why:
            return s.fail(why)
        
        # Update object state for the narrowest block
        B_mid.center = safe_center
        B_mid.top = h_mid_abs

    # Phase 4: Stack the Narrowest Block
    with step(r, 'place_narrow') as s:
        dest_narrow = place_on(B_mid, B_narrow, clear_over=0.03, 
                               orient=common_orient, descent_speed=v_descent)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', 
                                    close_s=grip_squeeze, track_max=track_tolerance, 
                                    check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow, wait=release_wait, relax=True)
        if why:
            return s.fail(why)

    return None
