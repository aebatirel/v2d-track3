from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank from the scene.
    2. Move the first pillar to a target position (standing).
    3. Move the second pillar to a target position (standing), ensuring a clear gap >= 4 cm.
    4. Place the plank across the tops of the two pillars, keeping it level.
    """

    # Target coordinates for the pillars and the center of the plank.
    # Distance between P1 and P2 is 8cm. 
    # With pillar width ~3cm, the clear gap is ~5cm (which is > 4cm required).
    # The plank length is 12-14cm, so a span of 8cm is well-supported.
    # Positions are moved slightly closer to the base (0.15m) to be in a very stable reach zone.
    P1_TARGET = (0.15, -0.04)
    P2_TARGET = (0.15, 0.04)
    C_TARGET = (0.15, 0.0)

    # --- Step 1: Move Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        sc = see(r)
        # The plank may be seen as a 'block' or a 'tray' due to its dimensions.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')
        
        # The plank is significantly longer (> 10cm) than the pillars (~3-4cm).
        plank = None
        pillars = []
        for p in candidates:
            if p.length > 0.10:
                plank = p
            else:
                pillars.append(p)
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        p1_seen = pillars[0]
        dest1 = place_at(P1_TARGET, z=0.0)
        
        # Using at='mid' explicitly. 
        # set track_max=None to avoid failing due to the lightness of the blocks.
        # Increase lift to ensure clear movement.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.02, track_max=None)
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
        
        plank = None
        pillars = []
        for p in candidates:
            if p.length > 0.10:
                plank = p
            else:
                pillars.append(p)
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # Identify the second pillar as the one not yet at the P1 target.
        p2_seen = max(pillars, key=lambda p: math.dist(p.center, P1_TARGET))
        
        # Record the height of the pillars for the plank's final placement.
        # We use p2_seen.top as the reference for the pillar height.
        pillar_top = p2_seen.top
        
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.02, track_max=None)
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
        # The long axis of the plank should align with the Y-axis (connecting the pillars).
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=('axis', math.pi/2))
        
        # The plank is more stable, but we still use a cautious lift.
        held, why = pick_for(r, plank_seen, dest_plank, lift=0.02)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest_plank):
            return s.fail('dropped')

    return None
