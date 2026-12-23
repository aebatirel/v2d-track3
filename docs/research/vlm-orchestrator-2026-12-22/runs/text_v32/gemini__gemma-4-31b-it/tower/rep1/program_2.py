from lib3 import *

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at bottom, middle-sized in the middle, and narrowest on top.
    """
    
    # Phase 1: Perception - Find the blocks
    with step(r, 'initial_look') as s:
        sc = see(r)
        # sc.all('block') returns parts of that kind, usually sorted by size (largest first)
        blocks = sc.all('block')
        if len(blocks) != 3:
            return s.fail('perception')
        
        # Ensure they are sorted by size (largest to smallest)
        blocks.sort(key=lambda p: p.radius, reverse=True)
        b_wide = blocks[0]
        b_mid = blocks[1]
        b_narrow = blocks[2]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Place middle block on the widest block
    with step(r, 'stack_mid_on_wide') as s:
        # Define place for middle block on wide block
        # Slow descent for stability
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        # Pick middle block; check_before_lift=True prevents dropping during the initial lift
        held_mid, why = pick_for(r, b_mid, dest_mid, check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
            
        # Put middle block on wide block
        why = put(r, held_mid, dest_mid, wait=0.5)
        if why:
            return s.fail(why)

    # Phase 3: Update perception - Find the remaining block and the tower
    # The tower (wide + mid) may now be perceived as one object or change kind.
    with step(r, 'update_look') as s:
        sc = see(r)
        # Filter for objects that could be blocks or the combined tower
        candidates = [p for p in sc.parts if p.kind in ('block', 'lid')]
        
        if len(candidates) < 2:
            # If the camera is obscured or fails to see one, we might fail perception
            # but we can try to rely on the previous narrow block's position if needed.
            # For now, we require at least two objects (tower and narrow block).
            return s.fail('perception')
        
        # Sort candidates by size (radius). The smallest is the narrow block, 
        # the largest is the current tower.
        candidates.sort(key=lambda p: p.radius)
        b_narrow_upd = candidates[0]
        b_tower = candidates[-1]
        s.note(tower_top=b_tower.top, narrow_center=b_narrow_upd.center)

    # Phase 4: Place narrowest block on the middle block (the tower)
    with step(r, 'stack_narrow_on_mid') as s:
        # Place the narrow block on top of the tower
        dest_narrow = place_on(b_tower, b_narrow_upd, descent_speed=0.01)
        
        # Pick narrow block with a verified grip
        held_narrow, why = pick_for(r, b_narrow_upd, dest_narrow, check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
            
        # Put narrow block on the tower
        why = put(r, held_narrow, dest_narrow, wait=0.5)
        if why:
            return s.fail(why)

    # Final Check
    with step(r, 'final_verification') as s:
        sc_final = see(r)
        s.note(parts_seen=len(sc_final.parts))

    return None
