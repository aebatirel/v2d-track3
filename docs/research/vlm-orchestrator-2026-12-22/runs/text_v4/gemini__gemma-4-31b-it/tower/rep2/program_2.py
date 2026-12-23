from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    The widest at the bottom, the middle-sized one in the middle, 
    and the narrowest on top.
    """
    
    # Phase 1: Initial perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width in descending order: [widest, medium, narrowest]
        blocks.sort(key=lambda b: b.width, reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Save original heights for manual tower height tracking
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Define a safe central location for the tower to maximize reachability
    tower_xy = [0.15, 0.0]

    # Phase 2: Move the widest block to the safe tower location
    with step(r, 'move_wide') as s:
        # We move the base block first to ensure the rest of the stack is reachable
        dest_wide = place_at(tower_xy, z=0.0)
        # Use 'mid' grasp for better stability with square blocks
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid')
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update our knowledge of B_wide's position
        B_wide.center = tower_xy

    # Phase 3: Place the medium block on the widest block
    with step(r, 'place_mid') as s:
        # Use place_on to target the center and top of B_wide
        dest_mid = place_on(B_wide, B_mid)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid')
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid's position and top height for the next block
        # Since it's now on B_wide, its center is B_wide's center
        B_mid.center = B_wide.center
        B_mid.top = h_wide + h_mid

    # Phase 4: Place the narrowest block on the medium block
    with step(r, 'place_narrow') as s:
        # Use the updated B_mid as the base
        dest_narrow = place_on(B_mid, B_narrow)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid')
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None
