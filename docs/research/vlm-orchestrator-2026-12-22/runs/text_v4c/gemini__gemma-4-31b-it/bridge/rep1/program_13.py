from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (small wooden blocks) and one plank (long flat block).
    - Goal: Plank rests on both pillars, level, with a clear gap >= 4 cm.
    
    Strategy:
      1. Use length to distinguish the plank from the pillars.
      2. Move the plank to a safe parking spot to clear the space.
      3. Position the pillars at (0.18, -0.06) and (0.18, 0.06).
      4. Place the plank across them at height z = pillar_top.
    """

    # Constants for target coordinates
    # Gap = 0.12m center-to-center. With pillars ~3cm wide, clear gap is ~9cm (> 4cm).
    P1_XY = (0.18, -0.06)
    P2_XY = (0.18, 0.06)
    PLANK_TARGET_XY = (0.18, 0.0)
    SAFE_PLANK_XY = (0.12, -0.12) 
    
    # 1. INITIAL PERCEPTION
    with step(r, 'initial_look') as s:
        r.home()
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Distinguish plank (longest) from pillars (short)
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if not plank or len(pillars) < 2:
            return s.fail('perception')
            
        # Store pillar height for the final placement
        z_pillar = pillars[0].top
        s.note(z_pillar=z_pillar)

    # 2. CLEAR THE PLANK
    # We move the plank first to avoid it being in the way or knocked over while moving pillars.
    with step(r, 'park_plank') as s:
        # The plank is thin (1-1.4cm). We use a tight close_s and track_max=None.
        # pick_for on a flat object will target the thin side edges.
        park_place = place_at(SAFE_PLANK_XY, z=0.0)
        held_p, why = pick_for(
            r, plank, park_place, 
            retries=2, close_s=0.1, track_max=None, check_before_lift=True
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
        # Find pillars: they are the short ones not at the safe spot.
        candidates = [p for p in sc1.all() if p.length < 0.07]
        if not candidates:
            return s.fail('perception')
        p1 = candidates[0]
        
        place1 = place_at(P1_XY, z=0.0)
        held1, why = pick_for(r, p1, place1, retries=2, close_s=0.3)
        if held1 is None:
            return s.fail(why)
        
        # Use a slower descent for stability
        res = put(r, held1, place1, descent_speed=0.01)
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
            p2 = candidates[0] # Fallback
        
        if p2 is None:
            return s.fail('perception')
            
        place2 = place_at(P2_XY, z=0.0)
        held2, why = pick_for(r, p2, place2, retries=2, close_s=0.3)
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2, descent_speed=0.01)
        if res:
            return s.fail(res)

    # 5. PLACE THE PLANK ACROSS
    with step(r, 'bridge_plank') as s:
        r.home()
        sc3 = see(r)
        # Find the plank: it should be the one nearest to SAFE_PLANK_XY.
        plank_now = None
        best_dist = 1.0
        for p in sc3.all():
            dist = math.sqrt((p.center[0] - SAFE_PLANK_XY[0])**2 + (p.center[1] - SAFE_PLANK_XY[1])**2)
            if dist < best_dist:
                best_dist = dist
                plank_now = p
        
        if plank_now is None:
            return s.fail('perception')
        
        # Target: middle of pillars, height = pillar top, oriented along Y-axis (pi/2)
        # We use the first observed z_pillar as a reference.
        place_plank = place_at(
            PLANK_TARGET_XY, 
            z=z_pillar, 
            orient=('axis', math.pi / 2),
            descent_speed=0.01
        )
        
        held_p, why = pick_for(
            r, plank_now, place_plank, 
            retries=2, track_max=None, close_s=0.1, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        # compliant=True allows the plank to slide slightly to settle on the tops.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

