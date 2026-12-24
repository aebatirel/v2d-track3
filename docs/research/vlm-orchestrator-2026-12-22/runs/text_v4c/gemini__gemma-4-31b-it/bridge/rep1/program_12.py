from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (wooden blocks standing on end) and one plank (long flat block).
    - Goal: Plank rests on both pillars, level, with a gap >= 4 cm.
    
    Strategy:
      1. Identify the plank and pillars by length (the plank is the longest).
      2. Move the plank to a safe parking spot to avoid interference.
      3. Place the two pillars at positions ensuring a gap > 4 cm.
      4. Place the plank across the pillars using a compliant descent.
    """

    # Target Coordinates
    # Pillar centers 12 cm apart (y = -0.06 and +0.06)
    # Pillar width is ~3 cm, so gap is ~9 cm, which is > 4 cm.
    P1_XY = (0.18, -0.06)
    P2_XY = (0.18, 0.06)
    PLANK_XY = (0.18, 0.0)
    SAFE_PLANK_XY = (0.10, -0.15) # Move plank far from the pillar target area
    
    with step(r, 'perception') as s:
        # Fold arm for a clear look
        r.home()
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Identify parts by length: plank is the longest, followed by two pillars.
        # Sorting is more robust than relying on the 'kind' attribute.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
            
        # Store the pillar height for the plank placement
        z_pillar = pillars[0].top
        s.note(z_pillar=z_pillar)

    # Step 1: Move the plank to a safe parking spot to clear the workspace.
    with step(r, 'clear_plank') as s:
        aside_place = place_at(SAFE_PLANK_XY, z=0.0)
        
        # The plank is thin (1.0-1.4 cm). Use a smaller close_s for a tighter grip
        # and track_max=None to avoid rejection due to depth noise on the thin surface.
        held_p, why = pick_for(
            r, plank, aside_place, 
            retries=3, close_s=0.2, lift=0.02, track_max=None, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        res = put(r, held_p, aside_place)
        if res:
            return s.fail(res)

    # Step 2: Move Pillar 1 to position.
    with step(r, 'move_pillar_1') as s:
        # Re-scan to update positions and detect if any part was knocked over.
        sc1 = see(r)
        pts1 = sorted(sc1.all(), key=lambda p: p.length, reverse=True)
        if len(pts1) < 3:
            # In case a pillar was misclassified or missed, try to find anything that isn't the plank.
            # The plank is the one near SAFE_PLANK_XY.
            plank_now = None
            for p in pts1:
                if abs(p.center[0] - SAFE_PLANK_XY[0]) < 0.05 and abs(p.center[1] - SAFE_PLANK_XY[1]) < 0.05:
                    plank_now = p
                    break
            
            pillars_now = [p for p in pts1 if p != plank_now]
            if len(pillars_now) < 1:
                return s.fail('perception')
            p1 = pillars_now[0]
        else:
            # Plank is index 0 (longest), pillars are 1 and 2.
            p1 = pts1[1]
        
        place1 = place_at(P1_XY, z=0.0)
        # Pillars are square blocks; mid-height grasp is usually appropriate.
        held1, why = pick_for(r, p1, place1, retries=3, close_s=0.4)
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # Step 3: Move Pillar 2 to position.
    with step(r, 'move_pillar_2') as s:
        sc2 = see(r)
        pts2 = sorted(sc2.all(), key=lambda p: p.length, reverse=True)
        if len(pts2) < 3:
            plank_now = None
            for p in pts2:
                if abs(p.center[0] - SAFE_PLANK_XY[0]) < 0.05 and abs(p.center[1] - SAFE_PLANK_XY[1]) < 0.05:
                    plank_now = p
                    break
            pillars_now = [p for p in pts2 if p != plank_now]
            if len(pillars_now) < 1:
                return s.fail('perception')
            # Select the pillar that is not yet at P1_XY.
            p2 = pillars_now[0]
            for p in pillars_now:
                if abs(p.center[0] - P1_XY[0]) > 0.03 or abs(p.center[1] - P1_XY[1]) > 0.03:
                    p2 = p
                    break
        else:
            # Select the pillar that is not at P1_XY.
            candidates = pts2[1:3]
            p2 = candidates[1] if abs(candidates[0].center[0] - P1_XY[0]) < 0.03 and abs(candidates[0].center[1] - P1_XY[1]) < 0.03 else candidates[0]
        
        place2 = place_at(P2_XY, z=0.0)
        held2, why = pick_for(r, p2, place2, retries=3, close_s=0.4)
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2)
        if res:
            return s.fail(res)

    # Step 4: Place the Plank across the pillars.
    with step(r, 'place_plank') as s:
        sc3 = see(r)
        # Find the plank again (the one at the safe spot).
        plank_now = None
        for p in sc3.all():
            if abs(p.center[0] - SAFE_PLANK_XY[0]) < 0.05 and abs(p.center[1] - SAFE_PLANK_XY[1]) < 0.05:
                plank_now = p
                break
        
        if plank_now is None:
            # Fallback to sorting by length.
            pts3 = sorted(sc3.all(), key=lambda p: p.length, reverse=True)
            if not pts3:
                return s.fail('perception')
            plank_now = pts3[0]
        
        # The plank spans the pillars.
        # Orient axis along Y-axis (azimuth pi/2) to connect P1 (y=-0.06) and P2 (y=+0.06).
        place_plank = place_at(
            PLANK_XY, 
            z=z_pillar, 
            orient=('axis', math.pi / 2),
            descent_speed=0.01
        )
        
        # Use track_max=None and a tight close_s for the thin plank.
        held_p, why = pick_for(
            r, 
            plank_now, 
            place_plank, 
            retries=3, track_max=None, close_s=0.2, lift=0.02, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        # Use compliant=True to let the plank settle on the pillar tops.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None
