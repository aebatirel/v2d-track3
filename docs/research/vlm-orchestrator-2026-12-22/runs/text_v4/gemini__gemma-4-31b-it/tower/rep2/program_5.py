from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Widest at the bottom, middle-sized in the middle, and narrowest on top.

    Strategy:
    1. Perceive all blocks and sort them by width to identify their roles.
    2. Move the widest block to a stable, central location to be the base.
    3. Place the medium block on the widest block.
    4. Place the narrowest block on the medium block.

    Improvements:
    - Use a tighter grip (close_s=0.15) to prevent the 'dropped' failures observed.
    - Use a slower descent_speed (0.01) and higher clear_over (0.05) to avoid knocking 
      the tower over ('toppled' failure).
    - Update part attributes (center and top) explicitly to ensure subsequent 
      'place_on' calls use the correct tower coordinates and height.
    """

    # Phase 1: Initial perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width (descending) to identify Wide, Mid, Narrow
        blocks.sort(key=lambda b: b.width, reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Heights are the absolute 'top' values measured when blocks are on the table
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Stable central location for the tower
    tower_xy = [0.20, 0.0]
    # Tighter grip setting to prevent 'dropped' labels
    grip_squeeze = 0.15

    # Phase 2: Move the widest block to the tower location
    with step(r, 'move_wide') as s:
        dest_wide = place_at(tower_xy, z=0.0)
        
        # mid-height grasp is generally best for stability
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', close_s=grip_squeeze)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update B_wide properties so the next block knows where the base is
        B_wide.center = tower_xy
        B_wide.top = h_wide

    # Phase 3: Place the medium block on the widest block
    with step(r, 'place_mid') as s:
        # Use slower descent and higher clearance to avoid toppling the base
        dest_mid = place_on(B_wide, B_mid, clear_over=0.05, descent_speed=0.01)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', close_s=grip_squeeze)
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid center and current tower height for the final block
        B_mid.center = tower_xy
        B_mid.top = h_wide + h_mid

    # Phase 4: Place the narrowest block on the medium block
    with step(r, 'place_narrow') as s:
        # B_mid now acts as the base at height h_wide + h_mid
        dest_narrow = place_on(B_mid, B_narrow, clear_over=0.05, descent_speed=0.01)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', close_s=grip_squeeze)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None
