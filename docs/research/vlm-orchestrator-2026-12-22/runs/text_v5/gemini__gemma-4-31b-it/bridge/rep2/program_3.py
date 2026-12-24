from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene.
    Pillars are tall and square (small length/width).
    Plank is long and flat (large length, small height).
    """
    parts = sc.all()
    if len(parts) < 3:
        return None, None
    
    # The plank is the object with the largest length (12-14cm vs 3cm)
    plank = max(parts, key=lambda p: p.length if p.length else 0)
    
    # Pillars are the remaining objects that are relatively tall
    others = [p for p in parts if p != plank]
    # We expect exactly two pillars. We sort by height to find the tallest ones.
    sorted_others = sorted(others, key=lambda p: p.top, reverse=True)
    pillars = sorted_others[:2]
    
    if len(pillars) < 2:
        return None, None
        
    return pillars, plank

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Move the plank to a safe distance to avoid covering pillars.
    2. Position the two pillars 8cm apart (gap = 5cm).
    3. Place the plank across the tops of the pillars.
    """
    
    # Initial perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        pillars, plank = get_bridge_parts(sc)
        if pillars is None or plank is None:
            return s.fail('perception')
        s.note(pillars_ids=[p.id for p in pillars], plank_id=plank.id)

    # Step 1: Move the plank aside to a very safe spot to ensure it doesn't cover pillars
    # Use a larger distance and clear_r to avoid accidentally placing it on a pillar.
    with step(r, 'move_plank_aside') as s:
        pl_aside = place_aside(r, plank, dist=0.2, scene=sc, clear_r=0.05)
        if pl_aside is None:
            # If a very far spot isn't found, try a closer one, but still check clearance
            pl_aside = place_aside(r, plank, dist=0.15, scene=sc, clear_r=0.05)
            if pl_aside is None:
                return s.fail('unreachable')
        
        held_pl, why = pick_for(r, plank, pl_aside)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, pl_aside)
        if why:
            return s.fail(why)

    # Target coordinates for pillars
    # Distance between centers = 8 cm (0.04 - (-0.04)). 
    # Pillar width = ~3 cm. Clear gap = 8 - 3 = 5 cm (>= 4 cm).
    # Plank length = 12-14 cm. 8 cm span is well within the plank's length.
    p_targets = [(0.18, 0.04), (0.18, -0.04)]
    
    # Step 2: Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            # Refresh scene to find current parts. 
            # We use sc.get(part) to maintain identity.
            sc_curr = see(r)
            pillar_obj = sc_curr.get(pillars[i])
            if pillar_obj is None:
                # Fallback: find any block that is tall and small
                candidates = sc_curr.all('block')
                # Filter out the plank (which might be seen as a block)
                candidates = [c for c in candidates if c.length < 0.05]
                if not candidates:
                    return s.fail('perception')
                pillar_obj = candidates[0]

            # orient=('faces', 0.0) aligns the pillar faces with the X-axis, 
            # meaning sides are parallel to the Y-axis (plank direction).
            dest = place_at(p_targets[i], z=0.0, orient=('faces', 0.0))
            
            held, why = pick_for(r, pillar_obj, dest)
            if held is None:
                return s.fail(why)
                
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # Step 3: Place the plank across the pillars
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        # The plank might have been misclassified as a tray/lid, so we use get_bridge_parts
        # or search for the object that was moved aside.
        _, curr_plank = get_bridge_parts(sc_final)
        if curr_plank is None:
            # Fallback: find the longest part in the scene
            all_p = sc_final.all()
            if not all_p:
                return s.fail('perception')
            curr_plank = max(all_p, key=lambda p: p.length if p.length else 0)
        
        # Target: midpoint between pillars, height equals pillar top.
        # Orientation: axis along the line connecting pillars (Y-axis, azimuth pi/2).
        plank_center = (0.18, 0.0)
        
        # Use the actual top of one of the placed pillars for height
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        plank_z = pillar_final.top if pillar_final else 0.04
        
        plank_orient = ('axis', math.pi / 2)
        dest_pl = place_at(plank_center, z=plank_z, orient=plank_orient)
        
        held_pl, why = pick_for(r, curr_plank, dest_pl)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None
