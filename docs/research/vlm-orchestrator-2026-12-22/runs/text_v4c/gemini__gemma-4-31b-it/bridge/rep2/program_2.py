from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars (standing blocks) and the plank (flat block/tray).
    2. Move the pillars to target positions that are reachable and separated
       by a distance D such that the plank can span them while leaving a gap >= 4cm.
    3. Place the plank across the top of the two pillars.
    """
    
    # Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        # The plank may be classified as a 'block' or a 'tray' depending on its size and height.
        # The pillars are always standing blocks.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            # We expect at least 3 blocks (2 pillars, 1 plank).
            return s.fail('perception')
        
        # The plank is the longest of these parts.
        plank = max(candidates, key=lambda b: b.length)
        pillars = [b for b in candidates if b is not plank]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # Use the first two pillars.
        p1_seen = pillars[0]
        p2_seen = pillars[1]
        
        # The height of the pillars is needed for the plank placement.
        # Since they are identical, the top of the first one is a good reference.
        pillar_top = p1_seen.top

    # Define target coordinates for the bridge components.
    # Reach is roughly 12-25 cm. We place them around 16 cm from base.
    # Pillars: (0.16, -0.04) and (0.16, 0.04). 
    # Distance D = 0.08m (8 cm). 
    # Pillar width w is 2.6-3.0 cm. Gap = D - w approx 5 cm (>= 4 cm req).
    # Span = D + w approx 11 cm (Plank L is 12-14 cm, so it spans both).
    P1_target = (0.16, -0.04)
    P2_target = (0.16, 0.04)
    C_target = (0.16, 0.0) # Midpoint for the plank
    
    # Move Pillar 1
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_target, z=0.0)
        held1, why1 = pick_for(r, p1_seen, dest1)
        if held1 is None:
            return s.fail(why1)
        why_put1 = put(r, held1, dest1)
        if why_put1:
            return s.fail(why_put1)
            
    # Move Pillar 2
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_target, z=0.0)
        held2, why2 = pick_for(r, p2_seen, dest2)
        if held2 is None:
            return s.fail(why2)
        why_put2 = put(r, held2, dest2)
        if why_put2:
            return s.fail(why_put2)
            
    # Place the plank across the two pillars.
    # Target z is the top of the pillars.
    # Orientation: plank's long axis ('axis') aligned with the line connecting pillars.
    # The line from P1 to P2 is along the Y-axis, which is azimuth pi/2.
    with step(r, 'place_plank') as s:
        dest_plank = place_at(C_target, z=pillar_top, orient=('axis', math.pi/2))
        held_p, why_p = pick_for(r, plank, dest_plank)
        if held_p is None:
            return s.fail(why_p)
        why_put_p = put(r, held_p, dest_plank)
        if why_put_p:
            return s.fail(why_put_p)
            
    return None
