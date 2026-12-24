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
    1. Identify the plank and pillars by length.
    2. Move the plank to a temporary 'aside' location to clear the workspace 
       and prevent collisions while moving pillars.
    3. Place the pillars at fixed coordinates (0.20, -0.05) and (0.20, 0.05).
       Distance between centers = 10 cm; gap = ~7 cm (>= 4 cm).
    4. Place the plank across the pillars.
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
            
        # Calculate the average pillar height for the bridge placement z
        avg_pillar_height = (pillars[0].top + pillars[1].top) / 2.0
        s.note(avg_pillar_height=avg_pillar_height)

    # Step 1: Move the plank aside to clear the workspace
    with step(r, 'clear_plank') as s:
        aside_place = place_aside(r, plank, dist=0.1, scene=sc, clear_r=0.05)
        if aside_place is None:
            return s.fail('perception')
        
        # Use slightly tighter grasp for the thin plank to prevent drops
        held_p, why = pick_for(
            r, plank, aside_place, 
            grab_options={'close_s': 0.3, 'lift': 0.02, 'check_before_lift': True}
        )
        if held_p is None:
            return s.fail(why)
        
        res = put(r, held_p, aside_place)
        if res:
            return s.fail(res)

    # Step 2: Move Pillar 1 to position
    with step(r, 'move_pillar_1') as s:
        place1 = place_at(P1_XY, z=0.0)
        # Grip pillars securely at mid-height.
        held1, why = pick_for(r, pillars[0], place1, grab_options={'close_s': 0.4})
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # Step 3: Move Pillar 2 to position
    with step(r, 'move_pillar_2') as s:
        place2 = place_at(P2_XY, z=0.0)
        held2, why = pick_for(r, pillars[1], place2, grab_options={'close_s': 0.4})
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2)
        if res:
            return s.fail(res)

    # Step 4: Place the Plank across the pillars
    with step(r, 'place_plank') as s:
        # Re-scan to find the plank in its new aside position
        sc2 = see(r)
        all_parts2 = sorted(sc2.all(), key=lambda p: p.length, reverse=True)
        if not all_parts2:
            return s.fail('perception')
        plank_now = all_parts2[0]
        
        # The plank's underside (reference point) goes to the pillar tops.
        # Orientation: long axis along the Y-axis (azimuth pi/2) to span the pillars.
        place_plank = place_at(
            PLANK_XY, 
            z=avg_pillar_height, 
            orient=('axis', math.pi / 2)
        )
        
        # Thin object settings to avoid drops during lift
        held_p, why = pick_for(
            r, 
            plank_now, 
            place_plank, 
            grab_options={'track_max': None, 'close_s': 0.3, 'lift': 0.02, 'check_before_lift': True}
        )
        if held_p is None:
            return s.fail(why)
        
        # Use compliant=True to allow the plank to settle on the pillar tops, 
        # absorbing camera calibration error.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

