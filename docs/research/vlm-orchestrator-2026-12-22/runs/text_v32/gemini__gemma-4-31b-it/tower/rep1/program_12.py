from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle, Narrowest (top).

    Strategy Improvements:
    1. Robust Perception: Treat all detected parts as potential blocks and sort by radius.
    2. Base Stability: Move the widest block to a known, highly reachable central position 
       ([0.15, 0.0]) first. This prevents 'unreachable' errors during subsequent 
       stacking phases and provides a consistent base.
    3. Tighter Grip: Reduced 'close_s' to 0.3 to ensure a firmer grasp on the 
       wooden surfaces, reducing 'dropped' failures.
    4. Iterative Updates: Re-scan the scene after every placement to ensure 
       accurate coordinates for the tower top and remaining blocks.
    5. Stability: Slow descent and significant wait times to let blocks settle.
    """

    # Phase 1: Initial Perception and Base Setup
    with step(r, 'setup_base') as s:
        r.home()
        sc = see(r)
        # Use all parts and sort by radius to handle potential misclassifications (e.g., blocks seen as cups)
        all_parts = sorted(sc.parts, key=lambda p: p.radius, reverse=True)
        if len(all_parts) < 3:
            return s.fail('perception')
        
        b_wide = all_parts[0]
        # Move the widest block to a safe, central location to guarantee reachability for the tower
        dest_wide = place_at([0.15, 0.0], z=0.0, descent_speed=0.01)
        
        # Grip settings for the widest block
        held_wide, why = pick_for(
            r, b_wide, dest_wide, 
            at='mid', 
            close_s=0.3, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_wide is None:
            return s.fail(why)
            
        why = put(r, held_wide, dest_wide, wait=0.5)
        if why:
            return s.fail(why)

    # Phase 2: Stack Middle Block on Wide Block
    with step(r, 'stack_mid') as s:
        r.home()
        sc = see(r)
        # Re-identify blocks: Wide is now at [0.15, 0.0], others are elsewhere
        # The widest is still the largest by radius
        all_parts = sorted(sc.parts, key=lambda p: p.radius, reverse=True)
        if len(all_parts) < 3:
            return s.fail('perception')
        
        b_wide = all_parts[0]
        b_mid = all_parts[1]
        
        dest_mid = place_on(b_wide, b_mid, descent_speed=0.01)
        
        held_mid, why = pick_for(
            r, b_mid, dest_mid, 
            at='mid', 
            close_s=0.3, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_mid is None:
            return s.fail(why)
            
        why = put(r, held_mid, dest_mid, wait=0.6)
        if why:
            return s.fail(why)

    # Phase 3: Stack Narrowest Block on Top
    with step(r, 'stack_narrow') as s:
        r.home()
        sc = see(r)
        # Find the remaining narrowest block and the current tower top
        all_parts = sorted(sc.parts, key=lambda p: p.radius)
        if len(all_parts) < 2:
            return s.fail('perception')
            
        b_narrow = all_parts[0]
        # The tower top is the part with the highest top surface
        others = [p for p in sc.parts if p is not b_narrow]
        if not others:
            return s.fail('perception')
        b_tower_top = max(others, key=lambda p: p.top)
        
        dest_narrow = place_on(b_tower_top, b_narrow, descent_speed=0.01)
        
        held_narrow, why = pick_for(
            r, b_narrow, dest_narrow, 
            at='mid', 
            close_s=0.3, 
            check_before_lift=True, 
            track_max=0.01
        )
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=0.6)
        if why:
            return s.fail(why)

    # Final clear of the workspace
    with step(r, 'final_clear') as s:
        r.home()

    return None
