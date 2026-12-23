from lib3 import *

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at bottom, middle-sized in the middle, and narrowest on top.
    
    The strategy is to identify the blocks by size, stack the middle one on the widest,
    then re-perceive the scene to find the current tower and the narrowest block,
    and finally stack the narrowest one on top.
    """
    
    # Phase 1: Initial Perception - Find and identify all blocks
    with step(r, 'initial_look') as s:
        sc = see(r)
        # sc.all('block') returns parts of kind 'block', usually sorted by size
        blocks = sc.all('block')
        if len(blocks) != 3:
            return s.fail('perception')
        
        # Ensure they are sorted by size (radius is a good proxy for width)
        # Largest to smallest
        blocks.sort(key=lambda p: p.radius, reverse=True)
        b_wide = blocks[0]
        b_mid = blocks[1]
        b_narrow = blocks[2]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Place middle block on the widest block
    with step(r, 'stack_mid_on_wide') as s:
        # Define place for middle block on wide block. 
        # Lower descent speed helps stability during the final seating.
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        # Pick middle block. 
        # close_s=0.3 provides a tighter grip to prevent dropping during carry.
        # check_before_lift=True ensures the gripper has successfully closed on the block.
        held_mid, why = pick_for(r, b_mid, dest_mid, close_s=0.3, check_before_lift=True)
        if held_mid is None:
            return s.fail(why)
            
        # Put middle block on wide block.
        # Increase wait time to let the block settle.
        why = put(r, held_mid, dest_mid, wait=0.5)
        if why:
            return s.fail(why)

    # Phase 3: Update perception - Find the current tower and the narrowest block
    # Once stacked, the tower (wide + mid) might be classified as 'block' or 'lid' 
    # depending on its resulting geometry seen by the camera.
    with step(r, 'update_look') as s:
        sc = see(r)
        # Filter for objects that are blocks or could be a tower (lid).
        candidates = [p for p in sc.parts if p.kind in ('block', 'lid')]
        
        if len(candidates) < 2:
            # If we don't see both the narrow block and the tower, we fail perception.
            return s.fail('perception')
        
        # Sort candidates by size (radius). 
        # The narrowest block will be the smallest, the tower the largest.
        candidates.sort(key=lambda p: p.radius)
        b_narrow_upd = candidates[0]
        b_tower = candidates[-1]
        s.note(tower_top=b_tower.top, narrow_center=b_narrow_upd.center)

    # Phase 4: Place narrowest block on the middle block (the tower)
    with step(r, 'stack_narrow_on_mid') as s:
        # Define the place for the narrow block on top of the current tower.
        dest_narrow = place_on(b_tower, b_narrow_upd, descent_speed=0.01)
        
        # Pick narrow block with tight grip and lift verification.
        held_narrow, why = pick_for(r, b_narrow_upd, dest_narrow, close_s=0.3, check_before_lift=True)
        if held_narrow is None:
            return s.fail(why)
            
        # Put narrow block on the tower.
        why = put(r, held_narrow, dest_narrow, wait=0.5)
        if why:
            return s.fail(why)

    # Final verification step to ensure the arm is folded away and state is logged.
    with step(r, 'final_verification') as s:
        sc_final = see(r)
        s.note(parts_seen=len(sc_final.parts))

    return None
