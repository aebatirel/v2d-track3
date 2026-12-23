from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle, Narrowest (top).

    Strategy:
    1. Robust Identification: Identify blocks by radius, ignoring the 'kind' labels 
       which can be misclassified (e.g., block as 'tray' or 'lid').
    2. Base Stability: Move the widest block to a central, reachable position (TOWER_XY).
    3. Firm Grip: Use a very tight 'close_s' (0.05) and 'check_before_lift=True' to prevent
       wooden blocks from slipping or being dragged.
    4. Dynamic Perception: Re-scan the scene after every placement. Use proximity to 
       TOWER_XY to identify the growing tower and radius to find remaining blocks.
    5. Lid-Correction: If a block is misclassified as a 'lid', its 'top' attribute refers 
       to the knob. We adjust the 'gap' in 'place_on' to target the plate's top surface.
    6. Steady Motion: Slow descent and appropriate wait times to ensure stability.
    """

    TOWER_XY = [0.17, 0.0]
    GRIP_CLOSE = 0.05    # Very tight grip for wooden surfaces
    DESCENT_SPEED = 0.01 # Slow descent to avoid toppling
    WAIT_TIME = 0.5      # Stability wait

    def get_base_top(p):
        """Returns the actual top surface height, correcting for lid misclassification."""
        if p.kind == 'lid' and p.knob:
            return p.knob['base_top']
        return p.top

    def get_gap_for_lid(p):
        """Returns a negative gap if the part is misclassified as a lid to offset the knob."""
        if p.kind == 'lid' and p.knob:
            return -(p.top - p.knob['base_top'])
        return 0.0

    # Phase 1: Setup Base (Widest Block)
    with step(r, 'setup_base') as s:
        r.home()
        sc = see(r)
        # Sort all detected parts by radius to find the widest
        all_parts = sorted(sc.parts, key=lambda p: p.radius, reverse=True)
        if len(all_parts) < 3:
            return s.fail('perception')
        
        b_wide = all_parts[0]
        dest_wide = place_at(TOWER_XY, z=0.0, descent_speed=DESCENT_SPEED)
        
        held_wide, why = pick_for(
            r, b_wide, dest_wide, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=0.006
        )
        if held_wide is None:
            return s.fail(why)
            
        why = put(r, held_wide, dest_wide, wait=WAIT_TIME)
        if why:
            return s.fail(why)

    # Phase 2: Stack Middle Block on Wide Block
    with step(r, 'stack_mid') as s:
        r.home()
        sc = see(r)
        # The tower base is now the part nearest to the target center
        tower_base = min(sc.parts, key=lambda p: np.linalg.norm(np.array(p.center) - np.array(TOWER_XY)))
        
        # The middle block is the largest remaining part
        others = sorted([p for p in sc.parts if p is not tower_base], key=lambda p: p.radius, reverse=True)
        if not others:
            return s.fail('perception')
        b_mid = others[0]
        
        # Use the corrective gap for lids
        gap_val = get_gap_for_lid(tower_base)
        dest_mid = place_on(tower_base, b_mid, gap=gap_val, descent_speed=DESCENT_SPEED)
        
        held_mid, why = pick_for(
            r, b_mid, dest_mid, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=0.006
        )
        if held_mid is None:
            return s.fail(why)
            
        why = put(r, held_mid, dest_mid, wait=WAIT_TIME)
        if why:
            return s.fail(why)

    # Phase 3: Stack Narrowest Block on Top
    with step(r, 'stack_narrow') as s:
        r.home()
        sc = see(r)
        
        # The tower top is the part nearest to TOWER_XY with the highest surface
        tower_candidates = [p for p in sc.parts if np.linalg.norm(np.array(p.center) - np.array(TOWER_XY)) < 0.05]
        if not tower_candidates:
            return s.fail('perception')
        b_tower_top = max(tower_candidates, key=lambda p: get_base_top(p))
        
        # The narrowest block is the one outside the tower zone
        others = [p for p in sc.parts if np.linalg.norm(np.array(p.center) - np.array(TOWER_XY)) > 0.05]
        if not others:
            return s.fail('perception')
        b_narrow = others[0] # Should be the last remaining block
        
        # Use the corrective gap for lids
        gap_val = get_gap_for_lid(b_tower_top)
        dest_narrow = place_on(b_tower_top, b_narrow, gap=gap_val, descent_speed=DESCENT_SPEED)
        
        held_narrow, why = pick_for(
            r, b_narrow, dest_narrow, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=0.006
        )
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=WAIT_TIME)
        if why:
            return s.fail(why)

    # Final move to clear the tower
    with step(r, 'final_clear') as s:
        r.home()

    return None

