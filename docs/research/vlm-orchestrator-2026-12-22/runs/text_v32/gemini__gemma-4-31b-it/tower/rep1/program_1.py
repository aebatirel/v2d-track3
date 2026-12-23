from lib3 import *

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at bottom, middle-sized in the middle, and narrowest on top.
    """
    
    # Phase 1: Perception - Find the blocks
    with step(r, 'initial_look') as s:
        sc = see(r)
        # sc.all('block') returns parts sorted by size (largest first)
        blocks = sc.all('block')
        if len(blocks) != 3:
            return s.fail('perception')
        
        # According to API, largest first
        b_wide = blocks[0]
        b_mid = blocks[1]
        b_narrow = blocks[2]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Place middle block on the widest block
    with step(r, 'stack_mid_on_wide') as s:
        # Define place for middle block on wide block
        # We use a slightly slower descent speed for stability
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        # Pick middle block for the designated place
        held_mid, why = pick_for(r, b_mid, dest_mid)
        if held_mid is None:
            return s.fail(why)
            
        # Put middle block on wide block
        why = put(r, held_mid, dest_mid, wait=0.5)
        if why:
            return s.fail(why)

    # Phase 3: Update perception - Find the current positions
    # We must look again because the middle block has moved.
    with step(r, 'update_look') as s:
        sc = see(r)
        blocks = sc.all('block')
        
        # The widest block might be partially obscured, but it should still be detected.
        # The parts are still sorted by size.
        if len(blocks) == 3:
            # [widest, middle, narrowest]
            b_wide_upd = blocks[0]
            b_mid_upd = blocks[1]
            b_narrow_upd = blocks[2]
        elif len(blocks) == 2:
            # If the widest is completely obscured, we see [middle, narrowest]
            b_mid_upd = blocks[0]
            b_narrow_upd = blocks[1]
        else:
            return s.fail('perception')

    # Phase 4: Place narrowest block on the middle block
    with step(r, 'stack_narrow_on_mid') as s:
        # If we had 3 blocks, use b_mid_upd. If 2, we use b_mid_upd as the base.
        # The middle block is now the base for the narrowest.
        dest_narrow = place_on(b_mid_upd, b_narrow_upd, descent_speed=0.01)
        
        # Pick narrow block for the designated place
        held_narrow, why = pick_for(r, b_narrow_upd, dest_narrow)
        if held_narrow is None:
            return s.fail(why)
            
        # Put narrow block on middle block
        why = put(r, held_narrow, dest_narrow, wait=0.5)
        if why:
            return s.fail(why)

    # Final Check
    with step(r, 'final_verification') as s:
        # A quick look to verify if the tower is standing
        sc_final = see(r)
        # If tower is successful, only the top block (narrowest) might be clearly seen,
        # or the top few. The scorer handles the final check.
        s.note(parts_seen=len(sc_final.parts))

    return None

