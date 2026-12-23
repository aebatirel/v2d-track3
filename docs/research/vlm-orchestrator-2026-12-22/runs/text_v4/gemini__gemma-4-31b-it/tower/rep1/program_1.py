from lib4 import *

def run(r, sk):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle (middle), Narrowest (top).
    The widest block will serve as the base.
    """
    
    # Phase 1: Initial perception to identify the blocks by size
    with step(r, 'perception_1') as s:
        sc = see(r)
        # Blocks are identified as 'block'. We sort them by radius (half-width)
        # in descending order: [widest, middle, narrowest].
        blocks = sorted(sc.all('block'), key=lambda p: p.radius, reverse=True)
        if len(blocks) < 3:
            return s.fail('perception')
        b_wide, b_mid, b_narrow = blocks[:3]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Place the middle block on the widest block
    with step(r, 'stack_mid') as s:
        # Define the destination: center of the widest block.
        # For block-on-block, reference point (bottom) goes to base.top.
        place_mid = place_on(b_wide, b_mid)
        
        # Plan a grasp that allows placing the middle block on the widest one.
        held_mid, why = pick_for(r, b_mid, place_mid)
        if held_mid is None:
            return s.fail(why)
            
        # Execute the move and placement.
        res = put(r, held_mid, place_mid)
        if res:
            return s.fail(res)

    # Phase 3: Update perception to find the current positions of the tower and the narrow block
    with step(r, 'perception_2') as s:
        sc = see(r)
        # After the first stack, the widest block might be obscured by the middle block.
        # We expect to see at least two blocks: the middle block (now on top of the wide one)
        # and the narrowest block (still on the table).
        blocks = sorted(sc.all('block'), key=lambda p: p.radius, reverse=True)
        if len(blocks) < 2:
            return s.fail('perception')
        
        # The two smallest seen are the middle and narrowest blocks.
        # blocks[-2] is the larger of these two (middle), blocks[-1] is the smallest (narrow).
        b_mid_current = blocks[-2]
        b_narrow_current = blocks[-1]
        s.note(mid_current=b_mid_current.center, narrow_current=b_narrow_current.center)

    # Phase 4: Place the narrowest block on the middle block
    with step(r, 'stack_narrow') as s:
        # Define the destination: center of the middle block.
        place_narrow = place_on(b_mid_current, b_narrow_current)
        
        # Plan a grasp for the narrowest block.
        held_narrow, why = pick_for(r, b_narrow_current, place_narrow)
        if held_narrow is None:
            return s.fail(why)
            
        # Execute the final placement.
        res = put(r, held_narrow, place_narrow)
        if res:
            return s.fail(res)

    return None
