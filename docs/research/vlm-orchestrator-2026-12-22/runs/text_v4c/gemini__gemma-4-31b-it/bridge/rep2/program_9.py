from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank from the initial scene.
    2. Move the pillars to target positions that ensure a gap > 4 cm.
    3. Place the plank across the tops of the pillars.
    
    Engineering choices:
    - Bridge center is placed at X=0.20m to ensure good reachability and wrist roll.
    - Pillars are separated by 10 cm (Y = +/- 0.05m), providing a clear gap of ~7 cm.
    - Use 'compliant=True' when placing the plank to prevent tipping the pillars.
    - Force 'block' kind to ensure generic mid-height grasping.
    """

    # Target coordinates for stability and reachability.
    # X=0.20 is typically a "sweet spot" for the SO-101 arm's workspace.
    P1_TARGET = (0.20, -0.05)
    P2_TARGET = (0.20, 0.05)
    C_TARGET = (0.20, 0.0)
    
    # Target orientation for the plank: along the Y-axis.
    PLANK_ORIENT = ('axis', math.pi / 2)

    # --- Step 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The plank is the longest object.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        p1_seen = pillars_seen[0]
        p2_seen = pillars_seen[1]
        
        # Force 'block' classification for consistent grasping.
        plank_seen.kind = 'block'
        p1_seen.kind = 'block'
        p2_seen.kind = 'block'
        
        # Capture pillar height for the bridge deck.
        pillar_top = p1_seen.top

    # --- Step 2: Position Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_TARGET, z=0.0)
        # Mid-height grasp for stability. track_max=None prevents failure on light parts.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 3: Position Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 4: Place the Plank ---
    with step(r, 'place_plank') as s:
        # Re-see to ensure the plank is correctly localized after moving pillars.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s.fail('perception')
        
        # Identify plank as the longest remaining part.
        plank_final = sorted(all_parts_final, key=lambda b: b.length, reverse=True)[0]
        plank_final.kind = 'block'
        
        # Place at the pillar height.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=PLANK_ORIENT)
        
        # Use more retries for the plank as it's the most critical piece.
        held, why = pick_for(r, plank_final, dest_plank, lift=0.03, retries=3, track_max=None)
        if held is None:
            return s.fail(why)
        
        # 'compliant=True' allows the plank to settle without pushing the pillars over.
        if put(r, held, dest_plank, compliant=True):
            return s.fail('dropped')

    return None
