from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (small wooden blocks) and one plank (long flat block).
    - Goal: Plank rests on both pillars, level, with a clear gap >= 4 cm.
    
    Strategy:
      1. Identify the plank (longest part) and two pillars (shortest parts).
      2. Move the plank to a safe parking spot to avoid collisions while positioning pillars.
      3. Move the two pillars to target positions (0.18, -0.04) and (0.18, 0.04).
      4. Place the plank across the pillars at the top height of the pillars.
    """

    # Target coordinates
    # Center-to-center = 0.08m. Pillar width ~ 0.03m. 
    # Clear gap = 0.08 - 0.03 = 0.05m (which is > 0.04m).
    P1_XY = (0.18, -0.04)
    P2_XY = (0.18, 0.04)
    PLANK_TARGET_XY = (0.18, 0.0)
    SAFE_PLANK_XY = (0.12, 0.12) 
    
    # 1. INITIAL PERCEPTION
    with step(r, 'initial_look') as s:
        r.home()
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Distinguish plank (longest) from pillars (shorter)
        # The plank is 12-14cm, pillars are 3.5-4.5cm tall (length in see() for a standing block is the height).
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if not plank or len(pillars) < 2:
            return s.fail('perception')
            
        # Store pillar height for the final placement
        z_pillar = pillars[0].top
        s.note(z_pillar=z_pillar)

    # 2. PARK THE PLANK
    # Moving the plank first to avoid it being in the way of pillar placement.
    with step(r, 'park_plank') as s:
        park_place = place_at(SAFE_PLANK_XY, z=0.0)
        # Using track_max=None and a reasonable close_s for a flat plank.
        held_p, why = pick_for(
            r, plank, park_place, 
            retries=2, close_s=0.2, track_max=None, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        res = put(r, held_p, park_place)
        if res:
            return s.fail(res)

    # 3. POSITION PILLAR 1
    with step(r, 'move_pillar_1') as s:
        r.home()
        sc1 = see(r)
        # Pillars are the shorter blocks.
        candidates = [p for p in sc1.all() if p.length < 0.07]
        if not candidates:
            return s.fail('perception')
        p1 = candidates[0]
        
        place1 = place_at(P1_XY, z=0.0)
        held1, why = pick_for(r, p1, place1, retries=2, close_s=0.3)
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # 4. POSITION PILLAR 2
    with step(r, 'move_pillar_2') as s:
        r.home()
        sc2 = see(r)
        # Find the pillar that is not already at P1_XY.
        candidates = [p for p in sc2.all() if p.length < 0.07]
        p2 = None
        for p in candidates:
            if abs(p.center[0] - P1_XY[0]) > 0.03 or abs(p.center[1] - P1_XY[1]) > 0.03:
                p2 = p
                break
        if p2 is None and candidates:
            p2 = candidates[0]
        
        if p2 is None:
            return s.fail('perception')
            
        place2 = place_at(P2_XY, z=0.0)
        held2, why = pick_for(r, p2, place2, retries=2, close_s=0.3)
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2)
        if res:
            return s.fail(res)

    # 5. PLACE THE PLANK ACROSS
    with step(r, 'bridge_plank') as s:
        r.home()
        sc3 = see(r)
        # Find the plank: it is the longest part.
        all_now = sc3.all()
        if not all_now:
            return s.fail('perception')
        plank_now = max(all_now, key=lambda p: p.length)
        
        # Target: middle of pillars, height = pillar top, oriented along Y-axis (pi/2)
        place_plank = place_at(
            PLANK_TARGET_XY, 
            z=z_pillar, 
            orient=('axis', math.pi / 2)
        )
        
        held_p, why = pick_for(
            r, plank_now, place_plank, 
            retries=2, track_max=None, close_s=0.2, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        # compliant=True allows the plank to settle on the pillars.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

