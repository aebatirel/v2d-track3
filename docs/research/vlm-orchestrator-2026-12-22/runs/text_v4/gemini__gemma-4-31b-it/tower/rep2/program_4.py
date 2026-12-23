from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Widest at the bottom, middle-sized in the middle, and narrowest on top.

    Strategy:
    1. Perceive all blocks and sort them by width to identify their roles.
    2. Move the widest block to a stable, central location (x=0.20, y=0.0) to be the base.
    3. Place the medium block on the widest block.
    4. Place the narrowest block on the medium block.

    Fixes from previous runs:
    - The previous 'dropped' failures (e.g., gap_mm = 41.9 for a 38.7mm block) 
      indicate the gripper was not closing enough to secure the part.
      Reducing 'close_s' (target gap/squeeze factor) to 0.3 to ensure a tighter grip.
    - Shifted the tower location to [0.20, 0.0] for better reachability and stability 
      across the different tower heights.
    - Retained 'at=mid' for grasping as it is generally the most stable for prisms.
    """

    # Phase 1: Initial perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width (descending)
        # For square blocks on the table, width is the smaller of length/width seen from above.
        blocks.sort(key=lambda b: b.width, reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Store heights for manual top-level updates
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Stable central location for the tower
    tower_xy = [0.20, 0.0]
    # Tighter grip setting to prevent 'dropped'
    grip_squeeze = 0.3

    # Phase 2: Move the widest block to the tower location
    with step(r, 'move_wide') as s:
        dest_wide = place_at(tower_xy, z=0.0)
        
        # Use a tighter grip and mid-height grasp
        held_wide, why = pick_for(r, B_wide, dest_wide, at='mid', close_s=grip_squeeze)
        if held_wide is None:
            return s.fail(why)
        
        why = put(r, held_wide, dest_wide)
        if why:
            return s.fail(why)
        
        # Update B_wide center for subsequent place_on calls
        B_wide.center = tower_xy

    # Phase 3: Place the medium block on the widest block
    with step(r, 'place_mid') as s:
        # place_on uses base.center and base.top
        # B_wide.top is the height of the first block
        dest_mid = place_on(B_wide, B_mid)
        
        held_mid, why = pick_for(r, B_mid, dest_mid, at='mid', close_s=grip_squeeze)
        if held_mid is None:
            return s.fail(why)
        
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)
        
        # Update B_mid center and top for the final block's target
        B_mid.center = tower_xy
        B_mid.top = h_wide + h_mid

    # Phase 4: Place the narrowest block on the medium block
    with step(r, 'place_narrow') as s:
        # B_mid now acts as the base with correct height
        dest_narrow = place_on(B_mid, B_narrow)
        
        held_narrow, why = pick_for(r, B_narrow, dest_narrow, at='mid', close_s=grip_squeeze)
        if held_narrow is None:
            return s.fail(why)
        
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None

