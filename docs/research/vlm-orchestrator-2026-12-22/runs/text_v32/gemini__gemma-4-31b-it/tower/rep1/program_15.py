from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stack three square blocks of different sizes into a tower.
    Order: Widest (bottom), Middle, Narrowest (top).

    Strategy:
    1. Robust Identification: Identify blocks by their radius, as 'kind' labels 
       can be inconsistent (e.g., blocks seen as 'lid' or 'tray').
    2. Stable Base: Move the widest block to a central, reachable position (TOWER_XY).
    3. Precision Gripping: Use a tight 'close_s' and 'check_before_lift=True' to 
       ensure wooden blocks don't slip. We use 'track_max=None' to be more 
       permissive with perception noise during the pick, relying on 'check_holding'.
    4. Dynamic Tower Tracking: After each placement, identify the current tower top 
       as the part nearest to TOWER_XY and the remaining blocks elsewhere.
    5. Height Correction: If a block is misclassified as a 'lid', its 'top' 
       attribute refers to the knob. We adjust the placement gap to target the 
       plate's surface.
    6. Stability: Use slow descent and a stability wait time to prevent toppling.
    """

    TOWER_XY = [0.17, 0.0]
    GRIP_CLOSE = 0.03    # Balanced tight grip for wooden blocks
    DESCENT_SPEED = 0.01 # Slow descent for stability
    WAIT_TIME = 0.5      # Time to settle

    def get_base_top(p):
        """Returns the actual top surface height, correcting for lid misclassification."""
        if p.kind == 'lid' and p.knob:
            return p.knob['base_top']
        return p.top

    def get_gap_for_base(p):
        """Returns a negative gap if the base is misclassified as a lid to offset the knob."""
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
            track_max=None # Be lenient with noise; rely on check_holding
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
        # Identify the current tower (widest block) and remaining blocks
        tower_base = min(sc.parts, key=lambda p: np.linalg.norm(np.array(p.center) - np.array(TOWER_XY)))
        
        # Remaining blocks sorted by radius
        others = sorted([p for p in sc.parts if p is not tower_base], key=lambda p: p.radius, reverse=True)
        if len(others) < 2:
            return s.fail('perception')
        b_mid = others[0]
        
        # Adjust for base misclassification
        gap_val = get_gap_for_base(tower_base)
        dest_mid = place_on(tower_base, b_mid, gap=gap_val, descent_speed=DESCENT_SPEED)
        
        held_mid, why = pick_for(
            r, b_mid, dest_mid, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=None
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
        
        # Identify current tower top (nearest to target and tallest)
        tower_candidates = [p for p in sc.parts if np.linalg.norm(np.array(p.center) - np.array(TOWER_XY)) < 0.05]
        if not tower_candidates:
            return s.fail('perception')
        b_tower_top = max(tower_candidates, key=lambda p: get_base_top(p))
        
        # Narrowest block is the remaining one
        others = [p for p in sc.parts if p is not b_tower_top]
        if not others:
            return s.fail('perception')
        b_narrow = min(others, key=lambda p: p.radius)
        
        # Adjust for base misclassification
        gap_val = get_gap_for_base(b_tower_top)
        dest_narrow = place_on(b_tower_top, b_narrow, gap=gap_val, descent_speed=DESCENT_SPEED)
        
        held_narrow, why = pick_for(
            r, b_narrow, dest_narrow, 
            at='mid', 
            close_s=GRIP_CLOSE, 
            check_before_lift=True, 
            track_max=None
        )
        if held_narrow is None:
            return s.fail(why)
            
        why = put(r, held_narrow, dest_narrow, wait=WAIT_TIME)
        if why:
            return s.fail(why)

    # Final clear
    with step(r, 'final_clear') as s:
        r.home()

    return None

