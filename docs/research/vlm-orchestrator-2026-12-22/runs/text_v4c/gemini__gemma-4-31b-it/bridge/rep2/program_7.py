from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank.
    2. Move the first pillar to a target position (standing).
    3. Move the second pillar to a target position (standing), ensuring a clear gap >= 4 cm.
    4. Place the plank across the tops of the two pillars, keeping it level.
    """

    # Target coordinates for the pillars and the center of the plank.
    # Distance between P1 and P2 is 10 cm.
    # With pillar width ~3 cm, the clear gap is ~7 cm (well above 4 cm required).
    # Positions are kept in a stable reach zone (~16 cm from base).
    P1_TARGET = (0.16, -0.05)
    P2_TARGET = (0.16, 0.05)
    C_TARGET = (0.16, 0.0)

    # --- Step 1: Move Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        sc = see(r)
        # Plank may be classified as 'tray' or 'block'
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')
        
        # Separate plank (longest) from pillars (shorter)
        sorted_parts = sorted(candidates, key=lambda p: p.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        p1_seen = pillars_seen[0]
        # Record the height of the pillar for the plank's final placement.
        pillar_top = p1_seen.top
        
        dest1 = place_at(P1_TARGET, z=0.0)
        
        # Grasping the pillar at mid-height. 
        # Using a slightly higher lift and track_max=None to handle light blocks.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 2: Move Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        sc = see(r)
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')
        
        sorted_parts = sorted(candidates, key=lambda p: p.length, reverse=True)
        pillars_seen = sorted_parts[1:]
        
        # Identify the second pillar as the one not yet at the P1 target.
        # Using a distance threshold to determine which pillar is where.
        p2_seen = None
        for p in pillars_seen:
            if math.dist(p.center, P1_TARGET) > 0.04:
                p2_seen = p
                break
        
        if p2_seen is None:
            # Fallback: just pick the one farthest from P1 target
            p2_seen = max(pillars_seen, key=lambda p: math.dist(p.center, P1_TARGET))
        
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 3: Place the Plank ---
    with step(r, 'place_plank') as s:
        sc = see(r)
        candidates = sc.all('block') + sc.all('tray')
        if not candidates:
            return s.fail('perception')
        
        # Identify the plank as the longest part.
        plank_seen = sorted(candidates, key=lambda b: b.length, reverse=True)[0]
        
        # The plank's reference point (underside) should be at the pillar top height.
        # Orientation goal: 'axis' along the Y-axis (pi/2) to span the two pillars.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=('axis', math.pi/2))
        
        # Grasping the plank.
        held, why = pick_for(r, plank_seen, dest_plank, lift=0.03)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest_plank):
            return s.fail('dropped')

    return None
