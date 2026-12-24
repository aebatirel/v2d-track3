from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (wooden blocks standing on end) and one plank (long flat block).
    - Goal: Plank rests on both pillars, level, with a gap >= 4 cm.
    
    Strategy:
      1. Identify the plank and pillars by length (plank is the longest).
      2. Move the plank to a safe 'aside' location to clear the workspace.
      3. Place the pillars at coordinates that ensure a gap > 4 cm (8 cm center-to-center).
      4. Place the plank across the pillars, using compliant descent to ensure it settles.
    """

    # Layout coordinates
    # Distance between pillar centers = 8 cm. 
    # Pillars are ~3 cm square, so clear gap is ~5 cm, satisfying the >= 4 cm requirement.
    P1_XY = (0.20, -0.04)
    P2_XY = (0.20, 0.04)
    PLANK_XY = (0.20, 0.0)
    
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # The plank is significantly longer than the pillars.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
            
        # Save the pillar height for the bridge's deck level.
        z_pillar = pillars[0].top
        s.note(z_pillar=z_pillar)

    # Step 1: Move the plank aside to clear the workspace.
    # We use place_aside to find a reachable, empty spot.
    with step(r, 'clear_plank') as s:
        aside_place = place_aside(r, plank, dist=0.1, scene=sc)
        if aside_place is None:
            # Fallback to a fixed position if place_aside fails for some reason.
            aside_place = place_at((0.12, 0.12), z=0.0)
        
        # Thin plank: use smaller close_s and check_before_lift for reliability.
        # Increase retries to 3 to handle potential grasp misses.
        held_p, why = pick_for(
            r, plank, aside_place, 
            retries=3, close_s=0.3, lift=0.02, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        res = put(r, held_p, aside_place)
        if res:
            return s.fail(res)

    # Step 2: Move Pillar 1 to position.
    with step(r, 'move_pillar_1') as s:
        place1 = place_at(P1_XY, z=0.0)
        # Pillar grasp: retries=3 to avoid failure on a single miss.
        held1, why = pick_for(r, pillars[0], place1, retries=3, close_s=0.4)
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # Step 3: Move Pillar 2 to position.
    with step(r, 'move_pillar_2') as s:
        place2 = place_at(P2_XY, z=0.0)
        held2, why = pick_for(r, pillars[1], place2, retries=3, close_s=0.4)
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2)
        if res:
            return s.fail(res)

    # Step 4: Place the Plank across the pillars.
    with step(r, 'place_plank') as s:
        # Re-scan to locate the plank in its current position.
        sc2 = see(r)
        all_parts2 = sorted(sc2.all(), key=lambda p: p.length, reverse=True)
        if not all_parts2:
            return s.fail('perception')
        plank_now = all_parts2[0]
        
        # The plank's reference point (underside) goes to the pillar tops.
        # Orientation: long axis along the Y-axis (azimuth pi/2) to span the pillars.
        place_plank = place_at(
            PLANK_XY, 
            z=z_pillar, 
            orient=('axis', math.pi / 2),
            descent_speed=0.01
        )
        
        # Use track_max=None for the thin plank to avoid rejecting the grasp 
        # based on noisy depth sensors when the part is held securely.
        held_p, why = pick_for(
            r, 
            plank_now, 
            place_plank, 
            retries=3, track_max=None, close_s=0.3, lift=0.02, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        # compliant=True allow the plank to settle naturally on the pillar tops
        # without being pushed over by slight coordinate errors.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

