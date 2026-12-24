from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (blocks standing on end) must be placed such that the plank (long block)
      can rest on both with a clear gap of at least 4 cm.
    - The plank must be level and spanning both pillars.
    
    Strategy:
    1. Identify the plank (longest part) and two pillars (the other two blocks).
    2. Move pillars to fixed, reachable positions in the robot's "sweet spot" (~20 cm from base).
    3. Place the plank across the pillars, ensuring the gap is >= 4 cm.
    """
    
    # Target positions for the bridge components.
    # We place pillars along a line at X=0.20 to ensure high reachability for the 5-axis arm.
    # P1 and P2 are at (0.20, 0.0) and (0.20, 0.08).
    # Distance D = 0.08 m.
    # Pillar width is ~0.03 m. Gap = 0.08 - 0.03 = 0.05 m (5 cm), which is > 4 cm.
    # Distance from base = sqrt(0.20^2 + 0.04^2) approx 0.204 m (within 12-25 cm range).
    P1_XY = (0.20, 0.0)
    P2_XY = (0.20, 0.08)
    PLANK_XY = (0.20, 0.04)
    
    with step(r, 'perception') as s:
        sc = see(r)
        # The plank is the longest part (12-14 cm). Pillars are smaller (~3 cm in XY plane).
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Sort by length to distinguish plank from pillars.
        # Plank will be first, pillars will follow.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # The pillar height is measured by 'top' when it is standing on end.
        pillar_height = pillars[0].top
        s.note(pillar_height=pillar_height)

    # Move Pillar 1
    with step(r, 'move_pillar_1') as s:
        # Reference point (underside) goes to the table (z=0.0).
        place1 = place_at(P1_XY, z=0.0)
        held1, why = pick_for(r, pillars[0], place1)
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # Move Pillar 2
    with step(r, 'move_pillar_2') as s:
        place2 = place_at(P2_XY, z=0.0)
        held2, why = pick_for(r, pillars[1], place2)
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2)
        if res:
            return s.fail(res)

    # Place the Plank across the pillars
    with step(r, 'place_plank') as s:
        # The plank's reference point (underside) should be at the top of the pillars.
        # The pillars are aligned along the Y-axis (from 0.0 to 0.08),
        # so the plank's long axis must be along the Y-axis (azimuth pi/2).
        place_plank = place_at(
            PLANK_XY, 
            z=pillar_height, 
            orient=('axis', math.pi / 2)
        )
        
        held_p, why = pick_for(r, plank, place_plank)
        if held_p is None:
            return s.fail(why)
        
        # Use compliant=True to help the plank settle across the two pillar tops.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

