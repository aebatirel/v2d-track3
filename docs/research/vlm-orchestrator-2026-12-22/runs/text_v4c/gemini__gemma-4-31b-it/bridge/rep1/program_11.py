from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (wooden blocks standing on end) and one plank (long flat block).
    - Goal: Plank rests on both pillars, level, with a gap >= 4 cm.
    
    Strategy:
      1. Identify the plank and pillars by length (the plank is significantly longer).
      2. Move the plank to a fixed safe spot to avoid interfering with pillar placement.
      3. Place the two pillars at positions that ensure a gap > 4 cm.
      4. Place the plank across the pillars using a compliant descent.
    """

    # Target Coordinates
    # Pillar centers 10cm apart (y = -0.05 and +0.05)
    # Pillar width is ~3cm, so gap is ~7cm, which is > 4cm.
    P1_XY = (0.15, -0.05)
    P2_XY = (0.15, 0.05)
    PLANK_XY = (0.15, 0.0)
    SAFE_PLANK_XY = (0.12, 0.12) # Fixed safe spot to avoid 'place_aside' proximity issues
    
    with step(r, 'perception') as s:
        # Ensure robot is home for a clear view
        r.home()
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Identify parts by length: plank is the longest, followed by two pillars.
        # We use the raw part objects to avoid issues with 'kind' misclassification.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
            
        z_pillar = pillars[0].top
        s.note(z_pillar=z_pillar)

    # Step 1: Move the plank to a safe parking spot to clear the workspace.
    with step(r, 'clear_plank') as s:
        # Use a fixed place_at for consistency
        aside_place = place_at(SAFE_PLANK_XY, z=0.0)
        
        # Thin plank: use smaller close_s and check_before_lift for reliability.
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
        # Re-scan to update positions after the plank was moved.
        sc1 = see(r)
        # Find pillars again by sorting (longest is plank, next two are pillars).
        pts1 = sorted(sc1.all(), key=lambda p: p.length, reverse=True)
        if len(pts1) < 3:
            return s.fail('perception')
        p1 = pts1[1]
        
        place1 = place_at(P1_XY, z=0.0)
        # Use a standard mid-height grasp for pillars.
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
            return s.fail('perception')
        # The pillar at the original position that isn't at P1_XY.
        p2 = pts2[2] if abs(pts2[1].center[0] - P1_XY[0]) < 0.02 and abs(pts2[1].center[1] - P1_XY[1]) < 0.02 else pts2[1]
        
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
        pts3 = sorted(sc3.all(), key=lambda p: p.length, reverse=True)
        if not pts3:
            return s.fail('perception')
        plank_now = pts3[0]
        
        # The plank spans the pillars. 
        # Orient axis along Y-axis (azimuth pi/2) to connect P1 (y=-0.05) and P2 (y=+0.05).
        place_plank = place_at(
            PLANK_XY, 
            z=z_pillar, 
            orient=('axis', math.pi / 2),
            descent_speed=0.01
        )
        
        # use track_max=None to prevent rejection due to depth noise on thin part.
        held_p, why = pick_for(
            r, 
            plank_now, 
            place_plank, 
            retries=3, track_max=None, close_s=0.3, lift=0.02, check_before_lift=True
        )
        if held_p is None:
            return s.fail(why)
        
        # Use compliant=True to let the plank settle on the pillar tops.
        res = put(r, held_p, place_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

