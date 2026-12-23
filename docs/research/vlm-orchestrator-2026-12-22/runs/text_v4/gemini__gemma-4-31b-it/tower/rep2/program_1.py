from lib4 import *

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    The widest at the bottom, the middle-sized one in the middle, 
    and the narrowest on top.
    """
    
    # Phase 1: Initial perception
    with step(r, 'perception_1') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Sort blocks by width in descending order: [widest, medium, narrowest]
        blocks.sort(key=lambda b: b.width, reverse=True)
        B_wide, B_mid, B_narrow = blocks
        
        # Save heights from initial look because the top blocks might not be seen later
        # (The API skips objects that do not reach down to within 3 cm of the table).
        h_wide = B_wide.top
        h_mid = B_mid.top
        h_narrow = B_narrow.top
        s.note(h_wide=h_wide, h_mid=h_mid, h_narrow=h_narrow)

    # Phase 2: Place the medium block on the widest block
    with step(r, 'place_mid') as s:
        # Use place_on to target the center of B_wide
        dest_mid = place_on(B_wide, B_mid)
        
        # Pick the medium block
        held_mid, why = pick_for(r, B_mid, dest_mid)
        if held_mid is None:
            return s.fail(why)
        
        # Put the medium block on the widest one
        why = put(r, held_mid, dest_mid)
        if why:
            return s.fail(why)

    # Phase 3: Update scene perception for the narrow block
    # We look again to get the most accurate position of B_mid (now on top of B_wide).
    with step(r, 'perception_2') as s:
        sc = see(r)
        blocks = sc.all('block')
        
        # If we see all 3, update our references based on the new measurements.
        if len(blocks) == 3:
            blocks.sort(key=lambda b: b.width, reverse=True)
            B_wide, B_mid, B_narrow = blocks
        # If we see only 2, B_mid is likely too high (above 3cm) and was skipped.
        elif len(blocks) == 2:
            blocks.sort(key=lambda b: b.width, reverse=True)
            # The seen ones are the widest (at bottom) and the narrowest (on table).
            B_wide = blocks[0]
            B_narrow = blocks[1]
            # Manually estimate B_mid's position based on B_wide and its original height.
            B_mid.center = B_wide.center
            B_mid.top = B_wide.top + h_mid
            s.note(B_mid_skipped=True)
        else:
            # If fewer than 2 blocks are seen, something went wrong.
            return s.fail('perception')

    # Phase 4: Place the narrowest block on the medium block
    with step(r, 'place_narrow') as s:
        # Use place_on to target the center of B_mid
        dest_narrow = place_on(B_mid, B_narrow)
        
        # Pick the narrowest block
        held_narrow, why = pick_for(r, B_narrow, dest_narrow)
        if held_narrow is None:
            return s.fail(why)
        
        # Put the narrowest block on the medium one
        why = put(r, held_narrow, dest_narrow)
        if why:
            return s.fail(why)

    return None

