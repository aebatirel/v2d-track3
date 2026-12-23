from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    The widest at the bottom, the middle-sized one in the middle, 
    and the narrowest on top.
    
    Strategy:
    1. Identify the three blocks and sort them by width.
    2. Move the widest block to a central, reachable location to serve as the base.
    3. Place the medium block on top of the widest block.
    4. Place the narrowest block on top of the medium block.
    
    Fixes from previous runs:
    - Increased 'close_s' to 0.8 in pick_for to ensure a tighter grip on the wooden blocks,
      addressing the 'dropped' failures observed in tests.
    - Explicitly tracked the tower's growing height to ensure place_on targets the 
      correct z-level for the subsequent blocks.
    """
    
    # Phase 1: Initial perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width in descending order: [widest, medium, narrowest]
        # width is the shorter of length/width seen from above for square blocks.
        blocks.sort(key=lambda b: b.width, reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Heights of blocks (since they are on the table, top is their actual height)
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Safe central location for the tower to ensure reachability for all steps
    tower_xy = [0.15, 0.0]

    # Phase 2: Move the widest block to the tower location
    with step(r, 'move_wide') as s:
        dest_wide = place_at(tower_xy, z=0.0)
        
        # Use a tighter grip (close_s=0.8) and mid-height grasp for stability
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', close_s=0.8)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update B_wide center for the next helper (place_on)
        B_wide.center = tower_xy

    # Phase 3: Place the medium block on the widest block
    with step(r, 'place_mid') as s:
        # place_on uses base.center and base.top
        # B_wide.top is currently the height of the first block
        dest_mid = place_on(B_wide, B_mid)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', close_s=0.8)
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid for the final placement:
        # Center is now the tower center, and its top is Wide_height + Mid_height
        B_mid.center = tower_xy
        B_mid.top = h_wide + h_mid

    # Phase 4: Place the narrowest block on the medium block
    with step(r, 'place_narrow') as s:
        # B_mid now has the correct top height for the final block
        dest_narrow = place_on(B_mid, B_narrow)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', close_s=0.8)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None

