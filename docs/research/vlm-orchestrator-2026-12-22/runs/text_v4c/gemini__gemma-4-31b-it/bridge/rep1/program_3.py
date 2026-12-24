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
    2. Place pillars at a distance that ensures a >4cm gap and is well within the arm's 
       reach sweet spot (approx 17-20 cm from base).
    3. Place the plank across the tops of the pillars.
    """
    
    # Target positions for the bridge components.
    # We use a layout perpendicular to the X-axis to avoid singularities and reach issues.
    # P1 and P2 are placed at x=0.17, y=±0.0375.
    # Center-to-center distance D = 0.075 m.
    # Pillar width is ~0.03 m. Gap = 0.075 - 0.03 = 0.045 m (4.5 cm), which is > 4 cm.
    # Distance from base = sqrt(0.17^2 + 0.0375^2) approx 0.174 m (well within 12-25 cm).
    P1_XY = (0.17, 0.0375)
    P2_XY = (0.17, -0.0375)
    PLANK_XY = (0.17, 0.0)
    
    with step(r, 'perception') as s:
        sc = see(r)
        # Collect all parts and sort by their 2D footprint length.
        # The plank is the longest (12-14 cm), pillars are short (~3 cm).
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # Pillar height is the 'top' measurement for a part standing on end.
        pillar_height = pillars[0].top
        s.note(pillar_height=pillar_height)

    # Move Pillar 1
    with step(r, 'move_pillar_1') as s:
        # Reference point (underside) goes to z=0.
        place1 = place_at(P1_XY, z=0.0, hover=0.1)
        held1, why = pick_for(r, pillars[0], place1)
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # Move Pillar 2
    with step(r, 'move_pillar_2') as s:
        place2 = place_at(P2_XY, z=0.0, hover=0.1)
        held2, why = pick_for(r, pillars[1], place2)
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2)
        if res:
            return s.fail(res)

    # Place the Plank across the pillars
    with step(r, 'place_plank') as s:
        # The plank's reference point (underside) should be at the top of the pillars.
        # The pillars are aligned along the Y-axis (from -0.0375 to 0.0375),
        # so the plank's long axis must be along the Y-axis (azimuth pi/2).
        place_plank = place_at(
            PLANK_XY, 
            z=pillar_height, 
            orient=('axis', math.pi / 2), 
            hover=0.1
        )
        
        held_p, why = pick_for(r, plank, place_plank)
        if held_p is None:
            return s.fail(why)
        
        # Using compliant=True allows the plank to settle naturally on the pillar tops.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

