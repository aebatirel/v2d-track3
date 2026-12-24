from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene.
    The plank is the longest part.
    Pillars are the tallest of the remaining parts.
    """
    all_parts = sc.parts
    if len(all_parts) < 3:
        return None, None
    
    # The plank is significantly longer than the pillars.
    # Use a safe default for length if not provided.
    plank = max(all_parts, key=lambda p: p.length if p.length else 0)
    
    # Pillars are the remaining tallest objects.
    others = [p for p in all_parts if p != plank]
    sorted_others = sorted(others, key=lambda p: p.top if p.top else 0, reverse=True)
    pillars = sorted_others[:2]
    
    if len(pillars) < 2:
        return None, None
        
    return pillars, plank

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Identify the plank and two pillars.
    2. Position the two pillars upright at a distance of 7cm.
    3. Place the plank across the tops of the pillars.
    """
    
    # 1. Initial perception
    with step(r, 'perception') as s:
        sc = see(r)
        pillars, plank = get_bridge_parts(sc)
        if pillars is None or plank is None:
            return s.fail('perception')
        
        p1_ref, p2_ref = pillars[0], pillars[1]
        plank_ref = plank

    # Bridge configuration:
    # Target coordinates: placed closer to the centerline (y=0.02) to improve reachability.
    # Distance = 7 cm. Clear gap = 7cm - pillar_width(~3cm) = ~4cm (meets minimum requirement).
    # Overlap = (plank_length(~12cm) - 7cm) / 2 = 2.5cm from centre (safe for pillar top).
    p_targets = [[0.14, 0.02], [0.21, 0.02]]
    p_refs = [p1_ref, p2_ref]
    
    # 2. Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            pillar_obj = sc_curr.get(p_refs[i])
            if pillar_obj is None:
                # Fallback: find block near target or tallest available block that isn't the plank
                pillar_obj = sc_curr.find('block', near=p_targets[i], within=0.1)
                if pillar_obj is None:
                    all_blocks = sc_curr.all('block')
                    if not all_blocks:
                        return s.fail('perception')
                    # Identify the current plank to exclude it
                    curr_plank = max(all_blocks, key=lambda p: p.length if p.length else 0)
                    others = [b for b in all_blocks if b != curr_plank]
                    if not others:
                        return s.fail('perception')
                    pillar_obj = max(others, key=lambda p: p.top if p.top else 0)
            
            if pillar_obj is None:
                return s.fail('perception')

            # Pillars should be oriented squarely.
            p_orient = ('faces', 0.0) if (pillar_obj.box is not None) else None
            dest = place_at(p_targets[i], z=0.0, orient=p_orient)
            
            # Pick the pillar by its mid-height for stability.
            held, why = pick_for(r, pillar_obj, dest, at='mid')
            if held is None:
                return s.fail(why)
                
            # Use compliant descent to prevent toppling the pillar.
            why = put(r, held, dest, compliant=True)
            if why:
                return s.fail(why)

    # 3. Place the plank across the pillars
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        curr_plank = sc_final.get(plank_ref)
        if curr_plank is None:
            # Fallback: the plank is the longest part in the current look.
            all_pts = sc_final.parts
            if not all_pts: return s.fail('perception')
            curr_plank = max(all_pts, key=lambda p: p.length if p.length else 0)
        
        # Target: midpoint between the two pillars.
        plank_target = [0.175, 0.02]
        
        # Find a pillar to determine the correct height for the plank's underside.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        if pillar_final is None:
            pillar_final = sc_final.find('block', near=p_targets[1], within=0.05)
        
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the X-axis.
        plank_orient = ('axis', 0.0)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # High hover to avoid collisions with pillars during carry.
        dest_pl.hover = plank_z + 0.06
        
        # Pick the plank. Try the primary target, then a slight shift if unreachable.
        held_pl, why = pick_for(r, curr_plank, dest_pl, at='mid')
        if held_pl is None:
            # Slight shift in Y to potentially avoid singularities or reach issues.
            dest_pl_alt = place_at([0.175, 0.04], z=plank_z, orient=plank_orient)
            dest_pl_alt.hover = plank_z + 0.06
            held_pl, why = pick_for(r, curr_plank, dest_pl_alt, at='mid')
            if held_pl is None:
                return s.fail(why)
            dest_pl = dest_pl_alt
        
        # Put the plank down carefully.
        why = put(r, held_pl, dest_pl, compliant=True)
        if why:
            return s.fail(why)

    return None
