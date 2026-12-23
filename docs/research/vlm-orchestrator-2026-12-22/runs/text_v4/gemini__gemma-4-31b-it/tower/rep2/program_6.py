from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Widest at the bottom, middle-sized in the middle, and narrowest on top.

    Strategy:
    1. Identify blocks and sort by width: Wide, Mid, Narrow.
    2. Leave the widest block in place to act as the base, reducing unnecessary movements
       and the risk of 'dropped' or 'grasp_miss' failures.
    3. Place the middle-sized block on the widest block.
    4. Place the narrowest block on the middle-sized block.

    Improvements based on previous failures:
    - Use 'close_s=0.4' for a firm but not extreme grip.
    - Use 'track_max=0.01' (10mm) to be more forgiving of slight shifts during picking.
    - Maintain slow descent (0.01 m/s) and high clearance (0.05 m) to prevent toppling.
    - Update the center and top attributes of the blocks as the tower grows to ensure
      subsequent 'place_on' calculations are accurate.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width (descending)
        blocks.sort(key=lambda b: b.width, reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Store original heights (assuming they are on the table)
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Grip and tolerance settings
    grip_squeeze = 0.4
    track_tolerance = 0.01

    # Phase 2: Place the medium block on the widest block
    with step(r, 'place_mid') as s:
        # place_on uses B_wide.top as the target z for the underside of B_mid
        dest_mid = place_on(B_wide, B_mid, clear_over=0.05, descent_speed=0.01)
        
        # Use mid-height grasp for stability
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', 
                                 close_s=grip_squeeze, track_max=track_tolerance)
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid to represent its new position and height in the tower
        B_mid.center = B_wide.center
        B_mid.top = h_wide + h_mid

    # Phase 3: Place the narrowest block on the medium block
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

