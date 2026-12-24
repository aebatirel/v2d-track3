from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge from two pillars and a plank.
    - Identify pillars (tall blocks) and plank (flat block).
    - Position pillars upright at a distance that allows the plank to span them with a gap >= 4cm.
    - Place the plank across the top of both pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # The plank or pillars might be misidentified as 'lid', so we consider both.
        all_candidates = sc.all('block') + sc.all('lid')
        if len(all_candidates) < 3:
            return s.fail('perception')
        
        # Distinguish pillars from plank by height (pillars: 3.5-4.5cm, plank: 1.0-1.4cm).
        # The two tallest are the pillars, the shortest is the plank.
        sorted_candidates = sorted(all_candidates, key=lambda b: b.top, reverse=True)
        pillars = sorted_candidates[:2]
        plank = sorted_candidates[-1]
        
        pillar_height = pillars[0].top
        s.note(pillar_height=pillar_height)

    # Target layout:
    # Pillars placed at (0.18, -0.04) and (0.18, 0.04).
    # Center-to-center distance D = 0.08m.
    # Pillar width W ~ 0.03m.
    # Gap = D - W ~ 0.05m (5cm >= 4cm).
    # Outer span = D + W ~ 0.11m (<= plank length 12-14cm).
    p1_xy = (0.18, -0.04)
    p2_xy = (0.18, 0.04)
    plank_xy = (0.18, 0.0)
    plank_az = math.pi / 2  # Align the plank's long axis with the Y-axis (spanning the pillars)

    # Move Pillar 1
    with step(r, 'place_pillar_1') as s:
        dest1 = place_at(p1_xy, z=0.0)
        held1, why = pick_for(r, pillars[0], dest1)
        if held1 is None:
            return s.fail(why)
        why = put(r, held1, dest1)
        if why:
            return s.fail(why)

    # Move Pillar 2
    with step(r, 'place_pillar_2') as s:
        dest2 = place_at(p2_xy, z=0.0)
        held2, why = pick_for(r, pillars[1], dest2)
        if held2 is None:
            return s.fail(why)
        why = put(r, held2, dest2)
        if why:
            return s.fail(why)

    # Move Plank
    with step(r, 'place_plank') as s:
        # Refresh look to locate the plank after pillars have been moved.
        sc_refresh = see(r)
        candidates_now = sc_refresh.all('block') + sc_refresh.all('lid')
        
        # Identify the plank by ensuring it is not at the target pillar locations.
        plank_now = None
        best_height = 100.0
        for p in candidates_now:
            dist1 = math.hypot(p.center[0] - p1_xy[0], p.center[1] - p1_xy[1])
            dist2 = math.hypot(p.center[0] - p2_xy[0], p.center[1] - p2_xy[1])
            # Exclude anything within 4cm of target pillar centers.
            if dist1 > 0.04 and dist2 > 0.04:
                if p.top < best_height:
                    best_height = p.top
                    plank_now = p
        
        if plank_now is None:
            # Fallback: if the heuristic fails, pick the shortest available candidate.
            if not candidates_now:
                return s.fail('perception')
            plank_now = sorted(candidates_now, key=lambda b: b.top)[0]

        # Reference point (underside) goes to the pillar height.
        dest_plank = place_at(plank_xy, z=pillar_height, orient=('axis', plank_az))
        
        held_plank, why = pick_for(r, plank_now, dest_plank)
        if held_plank is None:
            return s.fail(why)
        
        # Slower descent speed to avoid knocking over the pillars.
        dest_plank.descent_speed = 0.01 
        why = put(r, held_plank, dest_plank)
        if why:
            return s.fail(why)

    return None
