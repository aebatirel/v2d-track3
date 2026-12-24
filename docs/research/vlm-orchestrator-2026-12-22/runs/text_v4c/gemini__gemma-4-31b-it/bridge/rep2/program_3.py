from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank.
    2. Move the two pillars to target positions that are reachable and separated 
       by a distance that allows the plank to span them while leaving a gap >= 4cm.
    3. Place the plank across the tops of the two pillars.
    """

    # Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        # The plank is usually classified as 'block' or 'tray'.
        # The pillars are identical blocks.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')
        
        # The plank is the longest part.
        sorted_parts = sorted(candidates, key=lambda b: b.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:3]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        p1_seen = pillars_seen[0]
        p2_seen = pillars_seen[1]
        
        # The height of the pillars is needed for the plank placement.
        # Using the average height of the two identified pillars.
        pillar_top = (p1_seen.top + p2_seen.top) / 2.0

    # Define target coordinates.
    # Reach is roughly 12-25 cm. Target x = 0.17m is safe.
    # P1 and P2 are separated by 8 cm (center-to-center).
    # Pillar width w is 2.6-3.0 cm. Gap = D - w approx 5 cm (>= 4 cm requirement).
    # Span = D + w approx 11 cm (Plank L is 12-14 cm, so it spans both).
    P1_target = (0.17, -0.04)
    P2_target = (0.17, 0.04)
    C_target = (0.17, 0.0) # Midpoint for the plank
    
    # Move Pillar 1
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_target, z=0.0)
        # Use a tighter grip for the pillar to prevent toppling/slipping.
        held1, why1 = pick_for(r, p1_seen, dest1, close_s=0.4)
        if held1 is None:
            return s.fail(why1)
        why_put1 = put(r, held1, dest1)
        if why_put1:
            return s.fail(why_put1)
            
    # Move Pillar 2
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_target, z=0.0)
        held2, why2 = pick_for(r, p2_seen, dest2, close_s=0.4)
        if held2 is None:
            return s.fail(why2)
        why_put2 = put(r, held2, dest2)
        if why_put2:
            return s.fail(why_put2)
            
    # Place the plank across the two pillars.
    # Target z is the height of the pillars' tops.
    # Orientation: plank's long axis aligned with the line connecting the pillars (Y-axis).
    with step(r, 'place_plank') as s:
        dest_plank = place_at(C_target, z=pillar_top, orient=('axis', math.pi/2))
        # The plank is thin; use a tighter grip to avoid it slipping (dropped).
        held_p, why_p = pick_for(r, plank_seen, dest_plank, close_s=0.3)
        if held_p is None:
            return s.fail(why_p)
        why_put_p = put(r, held_p, dest_plank)
        if why_put_p:
            return s.fail(why_put_p)
            
    return None

