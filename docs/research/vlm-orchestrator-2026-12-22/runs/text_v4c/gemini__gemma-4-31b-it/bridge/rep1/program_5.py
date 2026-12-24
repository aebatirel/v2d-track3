from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (wooden blocks standing on end) and one plank (long flat block).
    - Requirement: Plank rests on both pillars, level, with a gap >= 4 cm.
    - Pillars: ~3 cm square, 3.5-4.5 cm tall.
    - Plank: 12-14 cm long, 2.4-3.0 cm wide, 1.0-1.4 cm thick.
    
    Strategy:
    1. Identify the plank and the two pillars using their geometry.
       - Plank: long length (>10 cm), low height (~1.2 cm).
       - Pillars: short length (~3 cm), tall height (~4 cm).
    2. Move pillars to (0.20, -0.05) and (0.20, 0.05).
       - Distance between centers = 10 cm.
       - Gap = 10 cm - ~3 cm (pillar width) = ~7 cm, which is >= 4 cm.
    3. Place the plank across them at (0.20, 0.0) with its axis along the Y-axis.
    """

    # Coordinates for the bridge layout
    P1_XY = (0.20, -0.05)
    P2_XY = (0.20, 0.05)
    PLANK_XY = (0.20, 0.0)

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Distinguish plank from pillars
        # Plank is the one with large length and small top
        # Pillars are the ones with small length (footprint) and large top (height)
        plank = None
        pillars = []
        for p in all_parts:
            if p.length > 0.10: # Likely the plank
                plank = p
            elif p.top > 0.03: # Likely a pillar standing on end
                pillars.append(p)
        
        if plank is None or len(pillars) < 2:
            # Fallback: sort by length if the specific height check fails
            sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
            plank = sorted_parts[0]
            pillars = sorted_parts[1:3]
            
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
            
        # Use the height of the first pillar for the plank's placement height
        pillar_height = pillars[0].top
        s.note(pillar_height=pillar_height)

    # Move Pillar 1
    with step(r, 'move_pillar_1') as s:
        place1 = place_at(P1_XY, z=0.0)
        # Pick the pillar. Since it's a block, standard pick_for is fine.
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
        # The plank's reference point (underside) goes to the top of the pillars.
        # Orientation: axis along the Y-axis (azimuth pi/2) to span the pillars.
        place_plank = place_at(
            PLANK_XY, 
            z=pillar_height, 
            orient=('axis', math.pi / 2)
        )
        
        # The plank is very thin. Standard pick_for might be sensitive to 
        # tracking errors during the check_holding phase. 
        # We set track_max=None to be more permissive for this thin part.
        held_p, why = pick_for(r, plank, place_plank, grab_options={'track_max': None})
        if held_p is None:
            return s.fail(why)
        
        # Use compliant=True to allow the plank to settle naturally on the pillar tops.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None
