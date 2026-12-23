from lib4 import *

def run(r, sk):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle (middle), Narrowest (top).
    
    Strategy:
    1. Identify blocks by size using an initial look.
    2. Stack the middle-sized block on the widest block.
    3. Re-perceive the scene to find the current tower and the narrowest block.
    4. Stack the narrowest block on top of the tower.
    
    To prevent the 'dropped' failure seen in tests, we use a firmer grip (close_s=0.7) 
    and enable check_before_lift.
    """
    
    # Phase 1: Initial perception to identify the blocks by size
    with step(r, 'perception_1') as s:
        sc = see(r)
        # Blocks are identified as 'block'. Sort by radius (half-width) descending.
        # The radius of the widest block will be the largest.
        blocks = sorted(sc.all('block'), key=lambda p: p.radius, reverse=True)
        if len(blocks) < 3:
            return s.fail('perception')
        
        b_wide, b_mid, b_narrow = blocks[:3]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Place the middle block on the widest block
    with step(r, 'stack_mid') as s:
        # The destination is centered on the widest block.
        place_mid = place_on(b_wide, b_mid)
        
        # Use a slightly higher close_s to ensure a firm grip on the wooden blocks.
        # check_before_lift ensures the object is held before moving.
        held_mid, why = pick_for(r, b_mid, place_mid, at='mid', close_s=0.7, check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
            
        # Use compliant=True to help the block settle flat and centered on the base.
        res = put(r, held_mid, place_mid, compliant=True)
        if res:
            return s.fail(res)

    # Phase 3: Update perception to locate the tower and the narrowest block
    with step(r, 'perception_2') as s:
        sc = see(r)
        # The tower (wide + mid) will typically be perceived as the largest 'block'.
        # The remaining block is the narrowest.
        blocks = sorted(sc.all('block'), key=lambda p: p.radius, reverse=True)
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Largest is the tower, smallest is the narrow block.
        b_tower = blocks[0]
        b_narrow_current = blocks[-1]
        s.note(tower_center=b_tower.center, narrow_center=b_narrow_current.center)

    # Phase 4: Place the narrowest block on the middle block (top of tower)
    with step(r, 'stack_narrow') as s:
        # Destination is the center of the current tower.
        place_narrow = place_on(b_tower, b_narrow_current)
        
        # Consistent grip settings as used for the middle block.
        held_narrow, why = pick_for(r, b_narrow_current, place_narrow, at='mid', close_s=0.7, check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
            
        # Use compliant=True for the final placement to ensure stability.
        res = put(r, held_narrow, place_narrow, compliant=True)
        if res:
            return s.fail(res)

    return None

