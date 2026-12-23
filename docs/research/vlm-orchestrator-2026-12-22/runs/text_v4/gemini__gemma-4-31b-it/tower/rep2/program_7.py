from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Widest at the bottom, middle-sized in the middle, and narrowest on top.

    Strategy:
    1. Identify blocks and sort by width: Wide, Mid, Narrow.
    2. Move the widest block to a centrally reachable position (0.18, 0.0). 
       This prevents 'later_unreachable' errors when placing blocks on top of it, 
       as the tower's height increases and the arm's kinematics become more constrained.
    3. Place the middle-sized block on the widest block.
    4. Place the narrowest block on the middle-sized block.
    
    Improvements:
    - Tighter grip (close_s=0.3) to prevent 'dropped' failures.
    - Explicit movement of the base block to a known safe workspace center.
    - Slow descent (0.01 m/s) and high clearance (0.05 m) to prevent toppling.
    - Corrected tracking of the tower's top height for subsequent placing.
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
        
        # Save heights
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Grip and tolerance settings
    grip_squeeze = 0.3
    track_tolerance = 0.01
    safe_center = (0.18, 0.0)

    # Phase 2: Move widest block to a safe center position
    with step(r, 'place_wide_base') as s:
        dest_wide = place_at(safe_center, z=0.0, clear_over=0.05, descent_speed=0.01)
        
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update B_wide's state to reflect its new location
        B_wide.center = safe_center

    # Phase 3: Place the medium block on the widest block
    with step(r, 'place_mid') as s:
        # place_on uses B_wide.top as the reference height for the underside of B_mid
        dest_mid = place_on(B_wide, B_mid, clear_over=0.05, descent_speed=0.01)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid state: it's now centered on B_wide and its top is higher
        B_mid.center = B_wide.center
        B_mid.top = h_wide + h_mid

    # Phase 4: Place the narrowest block on the medium block
    with step(r, 'place_narrow') as s:
        # place_on now uses the updated B_mid.top (h_wide + h_mid)
        dest_narrow = place_on(B_mid, B_narrow, clear_over=0.05, descent_speed=0.01)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', 
                                    close_s=grip_squeeze, track_max=track_tolerance)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None

