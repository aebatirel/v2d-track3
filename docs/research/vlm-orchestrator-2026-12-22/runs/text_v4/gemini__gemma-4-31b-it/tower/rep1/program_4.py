from lib4 import *

def run(r, sk):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle (middle), Narrowest (top).
    
    Strategy:
    1. Initial perception to identify the three blocks by size.
    2. Stack the middle-sized block on the widest block.
    3. Re-perceive the scene to locate the current tower (the combined wide and mid blocks) 
       and the narrowest block.
    4. Stack the narrowest block on top of the tower.
    
    To prevent 'dropped' failures (as seen in previous tests), we use a very firm grip 
    (close_s=0.8) and enable check_before_lift to ensure the block is secured 
    before moving it. Compliant putting is used to help the blocks settle flat.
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
        # The destination is centered on the widest block's top face.
        place_mid = place_on(b_wide, b_mid)
        
        # Use a high close_s (0.8) for a firmer grip on the wooden blocks.
        # check_before_lift ensures the object is held before the main lift begins.
        held_mid, why = pick_for(r, b_mid, place_mid, at='mid', close_s=0.8, check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
            
        # compliant=True allows the block to slide slightly to fit flat on the base.
        res = put(r, held_mid, place_mid, compliant=True)
        if res:
            return s.fail(res)

    # Phase 3: Update perception to locate the tower and the narrowest block
    with step(r, 'perception_2') as s:
        # Re-look at the scene to get the updated height and center of the tower.
        sc = see(r)
        # The tower (wide + mid) will typically be perceived as the largest 'block'.
        # The remaining block is the narrowest.
        blocks = sorted(sc.all('block'), key=lambda p: p.radius, reverse=True)
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Largest is the tower, smallest is the narrow block.
        b_tower = blocks[0]
        b_narrow_current = blocks[-1]
        s.note(tower_center=b_tower.center, tower_top=b_tower.top, narrow_center=b_narrow_current.center)

    # Phase 4: Place the narrowest block on the middle block (top of tower)
    with step(r, 'stack_narrow') as s:
        # Destination is the center of the current tower.
        place_narrow = place_on(b_tower, b_narrow_current)
        
        # Consistent firm grip settings as used for the middle block.
        held_narrow, why = pick_for(r, b_narrow_current, place_narrow, at='mid', close_s=0.8, check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
            
        # Use compliant=True for the final placement to ensure stability and alignment.
        res = put(r, held_narrow, place_narrow, compliant=True)
        if res:
            return s.fail(res)

    return None
