from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest at bottom, middle-sized in the middle, and narrowest on top.
    
    Strategy:
    1. Initial Perception: Identify the three blocks and sort them by size (radius).
    2. First Placement: Stack the middle-sized block onto the widest block.
    3. Update Perception: Re-scan the scene to find the current tower top (which may 
       be classified as a 'block' or a 'lid') and the remaining narrowest block.
    4. Second Placement: Stack the narrowest block onto the tower top.
    
    Stability and Reliability:
    - Use 'close_s=0.7' for a firmer grip to prevent blocks from slipping during lifts.
    - Use 'check_before_lift=True' to verify the grip immediately after closing jaws.
    - Set 'track_max=0.01' to be slightly more tolerant of minor sensor noise while
      still catching actual drops.
    - Use slow 'descent_speed=0.01' and increased 'wait=0.6' during placement to
      ensure the tower remains stable and doesn't topple.
    """
    
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        # Arm home to clear camera view
        r.home()
        sc = see(r)
        
        # Identify the three blocks. Fall back to all parts if 'block' kind filter is too strict.
        blocks = sc.all('block')
        if len(blocks) != 3:
            blocks = sc.parts
            if len(blocks) != 3:
                return s.fail('perception')
        
        # Sort blocks by radius (half-width) in descending order: [Wide, Mid, Narrow]
        blocks.sort(key=lambda p: p.radius, reverse=True)
        b_wide = blocks[0]
        b_mid = blocks[1]
        b_narrow = blocks[2]
        s.note(wide=b_wide.center, mid=b_mid.center, narrow=b_narrow.center)

    # Phase 2: Stack Middle Block on Widest Block
    with step(r, 'stack_mid_on_wide') as s:
        # Target: Middle block centered on Wide block.
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        # Secure grip: tighter close_s (0.7) and explicit mid-height grasp.
        held_mid, why = pick_for(
            r, b_mid, dest_mid, 
            at='mid', 
            close_s=0.7, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_mid is None:
            return s.fail(why)
            
        # Put the block down slowly and wait for it to settle.
        why = put(r, held_mid, dest_mid, wait=0.6)
        if why:
            return s.fail(why)

    # Phase 3: Update Perception to find Tower Top and Narrowest Block
    with step(r, 'update_look') as s:
        # Re-scan because the height of the scene has changed.
        sc = see(r)
        
        # We need to distinguish between the narrow block and the existing tower.
        if len(sc.parts) < 2:
            return s.fail('perception')
        
        # 1. The narrowest block is the one with the smallest radius.
        all_parts = sorted(sc.parts, key=lambda p: p.radius)
        b_narrow_upd = all_parts[0]
        
        # 2. The tower top is the part with the highest top surface among the others.
        # A stack of blocks often looks like a 'lid' (knob on a plate).
        others = [p for p in sc.parts if p is not b_narrow_upd]
        if not others:
            return s.fail('perception')
            
        b_tower_top = max(others, key=lambda p: p.top)
        s.note(tower_top_center=b_tower_top.center, narrow_center=b_narrow_upd.center)

    # Phase 4: Stack Narrowest Block on Middle Block (Tower Top)
    with step(r, 'stack_narrow_on_mid') as s:
        # Target: Narrow block centered on the current tower top.
        dest_narrow = place_on(b_tower_top, b_narrow_upd, descent_speed=0.01)
        
        # Secure grip for the smallest block.
        held_narrow, why = pick_for(
            r, b_narrow_upd, dest_narrow, 
            at='mid', 
            close_s=0.7, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=0.6)
        if why:
            return s.fail(why)

    # Final verification step.
    with step(r, 'final_verify') as s:
        sc_final = see(r)
        s.note(final_parts_count=len(sc_final.parts))

    return None
