from lib4 import *

def run(r, sk):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle (middle), Narrowest (top).
    """
    
    # Phase 1: Initial perception to identify the blocks by size
    with step(r, 'perception_1') as s:
        sc = see(r)
        # Blocks are identified as 'block'. Sort by radius (half-width) descending.
        blocks = sorted(sc.all('block'), key=lambda p: p.radius, reverse=True)
        if len(blocks) < 3:
            return s.fail('perception')
        
        b_wide, b_mid, b_narrow = blocks[:3]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Place the middle block on the widest block
    with step(r, 'stack_mid') as s:
        # The destination is the center of the widest block.
        place_mid = place_on(b_wide, b_mid)
        
        # Use check_before_lift=True to ensure the block is securely held before lifting.
        held_mid, why = pick_for(r, b_mid, place_mid, check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
            
        res = put(r, held_mid, place_mid)
        if res:
            return s.fail(res)

    # Phase 3: Update perception to find the tower and the narrow block
    with step(r, 'perception_2') as s:
        sc = see(r)
        # The stacked wide and middle blocks are usually seen as a single 'block' (the tower).
        # The tower will be the largest seen block.
        blocks = sorted(sc.all('block'), key=lambda p: p.radius, reverse=True)
        if len(blocks) < 2:
            return s.fail('perception')
        
        # The largest is the tower (base for the narrow block), the smallest is the narrow block.
        b_tower = blocks[0]
        b_narrow_current = blocks[-1]
        s.note(tower_center=b_tower.center, narrow_center=b_narrow_current.center)

    # Phase 4: Place the narrowest block on the middle block (now the tower)
    with step(r, 'stack_narrow') as s:
        # Destination is the center of the existing tower.
        place_narrow = place_on(b_tower, b_narrow_current)
        
        # Use check_before_lift=True for consistency and reliability.
        held_narrow, why = pick_for(r, b_narrow_current, place_narrow, check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
            
        res = put(r, held_narrow, place_narrow)
        if res:
            return s.fail(res)

    return None
