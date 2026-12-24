from lib4 import *

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (blocks standing on end) must be placed such that the plank (long block)
      can rest on both with a clear gap of at least 4 cm.
    - The plank must be level and spanning both pillars.
    """
    
    # Target positions for the bridge components
    # Robot reach is roughly 12-25 cm from base.
    # We place pillars along the X-axis (azimuth 0).
    # P1 at 15 cm, P2 at 23 cm.
    # Distance D = 8 cm. Pillar width ~ 3 cm.
    # Gap = D - width = 8 - 3 = 5 cm (>= 4 cm requirement).
    # Plank length 12-14 cm, span D = 8 cm. It will easily span the distance.
    P1_XY = (0.15, 0.0)
    P2_XY = (0.23, 0.0)
    PLANK_XY = (0.19, 0.0)
    
    with step(r, 'perception') as s:
        sc = see(r)
        # The plank may be classified as a 'block' or a 'tray' (low and long).
        # Pillars are standing on end, so their 2D footprint is small (~3cm).
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')
        
        # Sort by length (2D footprint). The longest is the plank.
        sorted_parts = sorted(candidates, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # The pillars are standing on end, so their 'top' is the pillar height.
        pillar_height = pillars[0].top
        s.note(pillar_height=pillar_height)

    # Move Pillar 1
    with step(r, 'move_pillar_1') as s:
        # We set a higher hover to ensure the pillar is lifted clear of other objects.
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
        # The reference point of the plank is its underside. 
        # We place it at the height of the pillars.
        # orient=('axis', 0.0) aligns the plank's long axis with the X-axis (connecting pillars).
        place_plank = place_at(PLANK_XY, z=pillar_height, orient=('axis', 0.0), hover=0.1)
        
        held_p, why = pick_for(r, plank, place_plank)
        if held_p is None:
            return s.fail(why)
        
        # Using compliant=True can help the plank settle slightly on the pillars
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

