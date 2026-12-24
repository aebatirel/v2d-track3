from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank.
    2. Move the pillars first to target positions that ensure the gap and reachability.
    3. Use high lift and a specific target to avoid knocking the plank.
    4. Move the plank last and place it across the pillars using compliance.

    Engineering Choices:
    - Pillar targets: (0.18, -0.04) and (0.18, 0.04).
      Center-to-center distance = 8 cm. 
      Approx pillar width = 3 cm.
      Clear gap = 8 - 3 = 5 cm (meets the >= 4 cm requirement).
      Total span = 8 + 3 = 11 cm. 
      Plank length (12-14 cm) will span these comfortably.
    - Target distance X=0.18m is well within reach and allows good wrist roll.
    - To avoid the "dropped" issue seen with the plank in previous runs, we only pick 
      the plank once at the very end.
    - Since the plank might be detected as a 'tray', we identify it by length 
      and force 'block' classification for consistent top-down grasping.
    - Used 'compliant=True' during plank placement to avoid toppling the pillars.
    """

    P1_TARGET = (0.18, -0.04)
    P2_TARGET = (0.18, 0.04)
    C_TARGET = (0.18, 0.0)
    PLANK_ORIENT = ('axis', math.pi / 2)

    # --- Step 1: Initial Perception ---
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
        
        # Force types for consistent behavior
        plank_seen.kind = 'block'
        p1_seen.kind = 'block'
        p2_seen.kind = 'block'
        
        # Save the estimated height of the pillars for the bridge deck.
        pillar_top = p1_seen.top

    # --- Step 2: Position Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_TARGET, z=0.0)
        # High lift to avoid dragging through the plank.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.05)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 3: Position Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.05)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 4: Place the Plank ---
    with step(r, 'place_plank') as s:
        # Re-see to locate the plank, as it might have shifted during pillar moves.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s.fail('perception')
        
        # The plank is still the longest part.
        plank_final = sorted(all_parts_final, key=lambda b: b.length, reverse=True)[0]
        plank_final.kind = 'block'
        
        # Target is the top of the pillars.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=PLANK_ORIENT, gap=0.002)
        
        # Use track_max=None because the plank is very thin (~1cm), making the gap sensor noisy.
        held, why = pick_for(r, plank_final, dest_plank, lift=0.05, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Use compliant descent to avoid pushing pillars over.
        if put(r, held, dest_plank, compliant=True):
            return s.fail('dropped')

    return None

