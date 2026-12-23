from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Widest at the bottom, middle-sized in the middle, and narrowest on top.

    Strategy:
    1. Identify and sort blocks by width: B_wide, B_mid, B_narrow.
    2. Move the widest block to a centrally reachable position (0.18, 0.0).
       This ensures that as the tower grows in height, the arm maintains 
       good kinematics and reachability.
    3. Place the medium block on the widest block.
    4. Place the narrowest block on the medium block.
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
        
        # Store original heights for stacking calculations
        # B.top for a block is its height from the table
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Configuration settings
    grip_squeeze = 0.3       # Tighter grip to prevent 'dropped'
    track_tolerance = 0.008  # Tolerance for grasp tracking
    safe_center = (0.18, 0.0) # Central workspace position for the tower

    # Phase 2: Establish the base (Widest Block)
    with step(r, 'place_wide_base') as s:
        # place_at does not take clear_over; use hover instead
        dest_wide = place_at(safe_center, z=0.0, hover=0.05, descent_speed=0.01)
        
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update B_wide's properties to reflect its new position
        B_wide.center = safe_center
        # top is already h_wide

    # Phase 3: Stack the medium block
    with step(r, 'place_mid') as s:
        # place_on uses base.top as the surface height
        dest_mid = place_on(B_wide, B_mid, clear_over=0.05, descent_speed=0.01)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid's properties so it can act as the base for the next block
        # The new top of the tower is h_wide + h_mid
        B_mid.center = B_wide.center
        B_mid.top = h_wide + h_mid

    # Phase 4: Stack the narrowest block
    with step(r, 'place_narrow') as s:
        # Now B_mid is the base
        dest_narrow = place_on(B_mid, B_narrow, clear_over=0.05, descent_speed=0.01)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', 
                                    close_s=grip_squeeze, track_max=track_tolerance)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None
