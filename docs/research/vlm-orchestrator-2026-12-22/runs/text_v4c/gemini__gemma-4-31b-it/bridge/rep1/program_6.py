from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (wooden blocks standing on end) and one plank (long flat block).
    - Requirement: Plank rests on both pillars, level, with a gap >= 4 cm.
    - Pillars: 2.6-3.0 cm square, 3.5-4.5 cm tall.
    - Plank: 12-14 cm long, 2.4-3.0 cm wide, 1.0-1.4 cm thick.
    
    Strategy:
    1. Identify the plank and the two pillars.
       - Plank: The longest part (approx 12-14 cm).
       - Pillars: The other two parts (approx 3 cm footprint).
    2. Place the pillars at (0.20, -0.05) and (0.20, 0.05).
       - Distance between centers = 10 cm.
       - Gap between pillars = 10 cm - ~3 cm = ~7 cm (>= 4 cm).
    3. Place the plank across the pillars.
       - Center at (0.20, 0.0).
       - Orientation: axis along the Y-axis (azimuth pi/2).
       - Height: average height of the pillars.
    """

    # Bridge layout coordinates
    P1_XY = (0.20, -0.05)
    P2_XY = (0.20, 0.05)
    PLANK_XY = (0.20, 0.0)

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # The plank is consistently the longest part.
        # The pillars are the other two blocks.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
            
        # Use average pillar height for the plank placement z
        avg_pillar_height = (pillars[0].top + pillars[1].top) / 2.0
        s.note(avg_pillar_height=avg_pillar_height)

    # Move Pillar 1 to position
    with step(r, 'move_pillar_1') as s:
        place1 = place_at(P1_XY, z=0.0)
        # Standard top-down grasp for a block.
        held1, why = pick_for(r, pillars[0], place1)
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # Move Pillar 2 to position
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
        # The plank's underside (reference point) goes to the pillar tops.
        # Orientation: long axis along the Y-axis (azimuth pi/2) to span the pillars.
        place_plank = place_at(
            PLANK_XY, 
            z=avg_pillar_height, 
            orient=('axis', math.pi / 2)
        )
        
        # The plank is very thin. We use track_max=None to avoid premature failure
        # during check_holding due to small tracking errors on a thin object.
        # check_before_lift=True ensures we actually have the part before lifting.
        held_p, why = pick_for(
            r, 
            plank, 
            place_plank, 
            grab_options={'track_max': None, 'check_before_lift': True}
        )
        if held_p is None:
            return s.fail(why)
        
        # Use compliant=True to allow the plank to slide/settle naturally on the 
        # pillar tops, accounting for small camera calibration errors.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

