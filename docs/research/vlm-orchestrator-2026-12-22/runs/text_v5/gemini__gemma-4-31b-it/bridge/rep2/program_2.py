from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene.
    Pillars are the tallest objects, plank is the longest object.
    We use general properties (length, top) rather than kind to be robust 
    against library misclassifications (e.g., block as tray or lid).
    """
    parts = sc.all()
    if len(parts) < 3:
        return None, None
    
    # The plank is significantly longer (12-14cm) than the pillars (3cm)
    plank = max(parts, key=lambda p: p.length if p.length else 0)
    
    # Pillars are the tallest objects remaining
    others = [p for p in parts if p != plank]
    sorted_others = sorted(others, key=lambda p: p.top, reverse=True)
    pillars = sorted_others[:2]
    
    if len(pillars) < 2:
        return None, None
        
    return pillars, plank

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Move plank aside to avoid collisions.
    2. Position two pillars at a distance of 10cm from each other.
    3. Place the plank across the pillars.
    """
    
    # Initial perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        pillars, plank = get_bridge_parts(sc)
        if pillars is None or plank is None:
            return s.fail('perception')
        s.note(pillars_ids=[p.id for p in pillars], plank_id=plank.id)

    # Step 1: Move the plank aside to clear the center workspace
    with step(r, 'move_plank_aside') as s:
        # Use place_aside to find a safe spot for the plank
        pl_aside = place_aside(r, plank, dist=0.1, scene=sc)
        if pl_aside is None:
            return s.fail('unreachable')
        
        held_pl, why = pick_for(r, plank, pl_aside)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, pl_aside)
        if why:
            return s.fail(why)

    # Target coordinates for pillars (10 cm apart)
    # (0.18, 0.05) and (0.18, -0.05)
    # Gap = 10cm - 3cm = 7cm (>= 4cm)
    # Span = 10cm + 3cm = 13cm (approx plank length)
    p_targets = [(0.18, 0.05), (0.18, -0.05)]
    
    # Step 2: Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            # Refresh scene to find current parts
            sc_curr = see(r)
            curr_pillars, curr_plank = get_bridge_parts(sc_curr)
            if curr_pillars is None:
                return s.fail('perception')
            
            # Match pillars by ID if possible, otherwise take the i-th tallest
            pillar = None
            for p in curr_pillars:
                if p.id == pillars[i].id:
                    pillar = p
                    break
            if pillar is None:
                pillar = curr_pillars[i]

            dest = place_at(p_targets[i], z=0.0, orient=('faces', 0.0))
            
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
                
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # Step 3: Place the plank across the pillars
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        curr_pillars, curr_plank = get_bridge_parts(sc_final)
        if curr_pillars is None or curr_plank is None:
            return s.fail('perception')
        
        # Target: midpoint between pillars, height equals pillar top
        # Orientation: axis along the line connecting pillars (y-axis, azimuth pi/2)
        plank_center = (0.18, 0.0)
        plank_z = curr_pillars[0].top
        plank_orient = ('axis', math.pi / 2)
        
        dest_pl = place_at(plank_center, z=plank_z, orient=plank_orient)
        
        # Using the current plank object found in final scene
        held_pl, why = pick_for(r, curr_plank, dest_pl)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None

