from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank.
    2. Move the first pillar to a fixed target position.
    3. Re-identify the remaining pillar (excluding the one already moved) and move it to a second target.
    4. Place the plank across the tops of the two pillars.
    """

    # Target coordinates: Safe distance from base, 8cm center-to-center gap.
    # Pillar width ~3cm, so gap = 8cm - 3cm = 5cm (>= 4cm).
    # Plank length 12-14cm, so span = 8cm + 3cm = 11cm (fits).
    P1_TARGET = (0.17, -0.04)
    P2_TARGET = (0.17, 0.04)
    C_TARGET = (0.17, 0.0)

    # --- Step 1: Move Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        sc = see(r)
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')
        
        # Identify the plank as the longest part; others are pillars.
        sorted_c = sorted(candidates, key=lambda b: b.length, reverse=True)
        # We pick either of the two shorter parts as the first pillar.
        p1_seen = sorted_c[1]
        
        dest1 = place_at(P1_TARGET, z=0.0)
        # Use a tighter close_s to ensure a firm grip on the pillar.
        held, why = pick_for(r, p1_seen, dest1, close_s=0.4)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 2: Move Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        # Re-see the scene to get current positions and avoid confusion in pick_for retries.
        sc = see(r)
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')
        
        sorted_c = sorted(candidates, key=lambda b: b.length, reverse=True)
        plank_seen = sorted_c[0]
        others = sorted_c[1:]
        
        # Distinguish between the pillar already at P1_TARGET and the remaining one.
        p1_now = min(others, key=lambda p: math.dist(p.center, P1_TARGET))
        p2_seen = [p for p in others if p is not p1_now][0]
        
        # Record the height of the pillars for the plank placement.
        pillar_top = p2_seen.top
        
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, close_s=0.4)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 3: Place the Plank ---
    with step(r, 'place_plank') as s:
        # Final look to find the plank.
        sc = see(r)
        candidates = sc.all('block') + sc.all('tray')
        if not candidates:
            return s.fail('perception')
        
        plank_seen = sorted(candidates, key=lambda b: b.length, reverse=True)[0]
        
        # Place the plank's underside (reference point) at the height of the pillar tops.
        # Orientation: axis aligned with the line connecting the pillars (Y-axis).
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=('axis', math.pi/2))
        
        held, why = pick_for(r, plank_seen, dest_plank, close_s=0.4)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest_plank):
            return s.fail('dropped')

    return None
