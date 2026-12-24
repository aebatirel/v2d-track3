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
    # Some planks might be misclassified as 'tray' or 'block'.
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
    2. Position the two pillars upright at a distance that ensures a clear gap of ~4.5cm.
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
    # Offset in Y (0.05) to stay in a reachable and stable area of the arm's workspace.
    # Targets: [0.16, 0.05] and [0.235, 0.05].
    # Distance = 7.5 cm. 
    # Clear gap = 7.5cm - pillar_width(~3cm) = ~4.5cm (meets minimum 4cm requirement).
    # Plank (12-14cm) center = [0.1975, 0.05].
    p_targets = [[0.16, 0.05], [0.235, 0.05]]
    p_refs = [p1_ref, p2_ref]
    
    # 2. Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            # Re-scan to get latest positions
            sc_curr = see(r)
            pillar_obj = sc_curr.get(p_refs[i])
            if pillar_obj is None:
                # Fallback: Find the tallest block that isn't the plank.
                all_parts = sc_curr.parts
                if not all_parts: return s.fail('perception')
                curr_plank = max(all_parts, key=lambda p: p.length if p.length else 0)
                others = [p for p in all_parts if p != curr_plank]
                if not others: return s.fail('perception')
                pillar_obj = max(others, key=lambda p: p.top if p.top else 0)
            
            if pillar_obj is None:
                return s.fail('perception')

            # Square orientation for the pillars.
            p_orient = ('faces', 0.0) if (pillar_obj.box is not None) else None
            dest = place_at(p_targets[i], z=0.0, orient=p_orient)
            
            # Pick the pillar by its mid-height.
            held, why = pick_for(r, pillar_obj, dest, at='mid')
            if held is None:
                return s.fail(why)
                
            # Use compliant descent to prevent toppling.
            why = put(r, held, dest, compliant=True)
            if why:
                return s.fail(why)

    # 3. Place the plank across the pillars
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        curr_plank = sc_final.get(plank_ref)
        if curr_plank is None:
            # Fallback: identify plank as the longest part.
            all_pts = sc_final.parts
            if not all_pts: return s.fail('perception')
            curr_plank = max(all_pts, key=lambda p: p.length if p.length else 0)
        
        # Target: midpoint between the two pillars.
        plank_target = [0.1975, 0.05]
        
        # Determine the correct height for the plank's underside based on pillars.
        # Find the closest block to one of the pillar targets.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        if pillar_final is None:
            pillar_final = sc_final.find('block', near=p_targets[1], within=0.05)
        
        # Reference point for a plank (lying flat) is its underside.
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the X-axis.
        plank_orient = ('axis', 0.0)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # High hover to ensure the arm and plank clear the pillars during transport.
        dest_pl.hover = plank_z + 0.10
        
        # Pick the plank. Try primary target.
        held_pl, why = pick_for(r, curr_plank, dest_pl, at='mid')
        if held_pl is None:
            # If unreachable, try a slight shift in Y to avoid singularity or joint limits.
            dest_pl_alt = place_at([0.1975, 0.07], z=plank_z, orient=plank_orient)
            dest_pl_alt.hover = plank_z + 0.10
            held_pl, why = pick_for(r, curr_plank, dest_pl_alt, at='mid')
            if held_pl is None:
                return s.fail(why)
            dest_pl = dest_pl_alt
        
        # Place the plank carefully.
        why = put(r, held_pl, dest_pl, compliant=True)
        if why:
            return s.fail(why)

    return None

