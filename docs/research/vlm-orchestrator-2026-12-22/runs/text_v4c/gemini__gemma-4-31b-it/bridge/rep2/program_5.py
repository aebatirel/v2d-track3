from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank.
    2. Move the first pillar to a target position.
    3. Move the second pillar to another target position, maintaining a gap of ~5cm.
    4. Place the plank across the tops of the two pillars.
    """

    # Target coordinates for the pillars and the center of the plank.
    # Distance between P1 and P2 is 8cm. 
    # With pillar width ~3cm, the clear gap is ~5cm (which is > 4cm required).
    # The plank length is 12-14cm, so a span of 8cm is well-supported.
    P1_TARGET = (0.17, -0.04)
    P2_TARGET = (0.17, 0.04)
    C_TARGET = (0.17, 0.0)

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
        
        if not pillars:
            return s.fail('perception')
        
        p1_seen = pillars[0]
        dest1 = place_at(P1_TARGET, z=0.0)
        
        # use a small close_s (0.2m) to ensure the robot is very close to the 
        # small pillar before closing jaws, reducing the risk of knocking it over.
        held, why = pick_for(r, p1_seen, dest1, close_s=0.2)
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
        
        # Re-identify pillars and plank
        plank = None
        pillars = []
        for p in candidates:
            if p.length > 0.10:
                plank = p
            else:
                pillars.append(p)
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # The second pillar is the one not already at P1_TARGET.
        p2_seen = max(pillars, key=lambda p: math.dist(p.center, P1_TARGET))
        
        # Record the height of the pillars for the plank's final placement.
        pillar_top = p2_seen.top
        
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, close_s=0.2)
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
        
        # Use a slightly larger close_s for the plank as it's wider and more stable.
        held, why = pick_for(r, plank_seen, dest_plank, close_s=0.3)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest_plank):
            return s.fail('dropped')

    return None

