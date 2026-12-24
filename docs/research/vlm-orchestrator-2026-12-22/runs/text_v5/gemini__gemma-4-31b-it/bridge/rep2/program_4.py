from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene.
    Pillars are small blocks (roughly 3cm x 3cm) and relatively tall (3.5-4.5cm).
    Plank is a long block (12-14cm).
    """
    parts = sc.all()
    if len(parts) < 3:
        return None, None
    
    # The plank is the object with the largest length.
    plank = max(parts, key=lambda p: p.length if p.length else 0)
    
    # Pillars are the remaining objects that are relatively tall.
    others = [p for p in parts if p != plank]
    sorted_others = sorted(others, key=lambda p: p.top if p.top else 0, reverse=True)
    pillars = sorted_others[:2]
    
    if len(pillars) < 2:
        return None, None
        
    return pillars, plank

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Move the plank to a safe, reachable spot to avoid collisions.
    2. Position the two pillars upright at a distance that allows the plank to span.
    3. Place the plank across the tops of the pillars.
    """
    
    # 1. Initial perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        pillars, plank = get_bridge_parts(sc)
        if pillars is None or plank is None:
            return s.fail('perception')
        s.note(pillars_ids=[p.id for p in pillars], plank_id=plank.id)

    # 2. Move the plank aside.
    # We move the plank first to clear the workspace for the pillars.
    # Using a smaller distance to increase reachability.
    with step(r, 'move_plank_aside') as s:
        pl_aside = place_aside(r, plank, dist=0.1, scene=sc, clear_r=0.03)
        if pl_aside is None:
            # Try an even closer spot if the first one isn't reachable.
            pl_aside = place_aside(r, plank, dist=0.08, scene=sc, clear_r=0.03)
            if pl_aside is None:
                # Last resort: fixed safe coordinate known to be generally reachable.
                pl_aside = place_at([0.12, 0.12], z=0.0)
        
        held_pl, why = pick_for(r, plank, pl_aside)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, pl_aside)
        if why:
            return s.fail(why)

    # Bridge configuration:
    # Distance between pillars: 8 cm (0.04 - (-0.04)). 
    # Pillar width: ~3 cm. Clear gap: 8 - 3 = 5 cm (meets the >= 4 cm requirement).
    # Plank length: 12-14 cm. 8 cm span is easily covered.
    # We use x=0.17 to keep it within a very reachable zone of the SO-101.
    p_targets = [(0.17, 0.04), (0.17, -0.04)]
    
    # 3. Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            pillar_obj = sc_curr.get(pillars[i])
            if pillar_obj is None:
                # Fallback: search for any block that fits the pillar size.
                candidates = sc_curr.all('block')
                candidates = [c for c in candidates if c.length < 0.06]
                if not candidates:
                    return s.fail('perception')
                pillar_obj = candidates[0]

            # align faces with X-axis; the pillar stands on its end.
            dest = place_at(p_targets[i], z=0.0, orient=('faces', 0.0))
            
            held, why = pick_for(r, pillar_obj, dest)
            if held is None:
                return s.fail(why)
                
            # Use compliant=True to reduce the risk of toppling during placement.
            why = put(r, held, dest, compliant=True)
            if why:
                return s.fail(why)

    # 4. Place the plank across the pillars
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        # Re-identify the plank in the new scene.
        _, curr_plank = get_bridge_parts(sc_final)
        if curr_plank is None:
            # Fallback: use the longest block in the scene.
            all_p = sc_final.all()
            if not all_p:
                return s.fail('perception')
            curr_plank = max(all_p, key=lambda p: p.length if p.length else 0)
        
        # Midpoint between pillars.
        plank_target = (0.17, 0.0)
        
        # Determine height based on the actual placed pillar.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the line connecting the pillars (Y-axis, azimuth pi/2).
        plank_orient = ('axis', math.pi / 2)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # pick_for uses the destination to optimize the grasp for reachability.
        held_pl, why = pick_for(r, curr_plank, dest_pl)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None

