from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene.
    Plank is the longest block.
    Pillars are the tallest remaining blocks.
    """
    all_parts = sc.all('block')
    if len(all_parts) < 3:
        return None, None
    
    # The plank is the longest part.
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
    2. Position the two pillars upright at a distance of 8cm.
    3. Place the plank across the tops of the pillars.
    
    To save time and avoid TimeoutErrors, we skip moving the plank aside
    unless it is directly in the target area.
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
    # Center at [0.16, 0.0]. Pillars at [0.12, 0.0] and [0.20, 0.0].
    # Distance = 8 cm. Gap ~ 5 cm (meets >= 4 cm).
    p_targets = [[0.12, 0.0], [0.20, 0.0]]
    p_refs = [p1_ref, p2_ref]
    
    # 2. Position the pillars
    # We move pillars first. If they are placed correctly, we then place the plank.
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            pillar_obj = sc_curr.get(p_refs[i])
            if pillar_obj is None:
                # Fallback if identity lost
                pillar_obj = sc_curr.find('block', near=p_targets[i], within=0.1)
                if pillar_obj is None:
                    blocks = sc_curr.all('block')
                    # Filter out the plank (the longest one)
                    pl_curr = max(blocks, key=lambda p: p.length if p.length else 0)
                    pillar_obj = next((b for b in blocks if b != pl_curr), None)
            
            if pillar_obj is None:
                return s.fail('perception')

            # Align sides with the X-axis for stability and a clean bridge.
            dest = place_at(p_targets[i], z=0.0, orient=('faces', 0.0))
            
            # Mid-height grasp is usually stable for these pillars.
            held, why = pick_for(r, pillar_obj, dest, at='mid')
            if held is None:
                return s.fail(why)
                
            # Use compliant descent to avoid toppling during placement.
            why = put(r, held, dest, compliant=True)
            if why:
                return s.fail(why)

    # 3. Place the plank across the pillars
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        curr_plank = sc_final.get(plank_ref)
        if curr_plank is None:
            all_pts = sc_final.all('block')
            if not all_pts: return s.fail('perception')
            curr_plank = max(all_pts, key=lambda p: p.length if p.length else 0)
        
        # Midpoint between the two pillars.
        plank_target = [0.16, 0.0]
        
        # Determine target height based on a placed pillar's top.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        if pillar_final is None:
            pillar_final = sc_final.find('block', near=p_targets[1], within=0.05)
        
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the X-axis (az=0.0).
        # This target is chosen to be well within the reachable workspace.
        plank_orient = ('axis', 0.0)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # Grab the plank mid-height.
        held_pl, why = pick_for(r, curr_plank, dest_pl, at='mid')
        if held_pl is None:
            # If unreachable, try a slight shift in target to avoid joint limits.
            dest_pl_alt = place_at([0.17, 0.0], z=plank_z, orient=plank_orient)
            held_pl, why = pick_for(r, curr_plank, dest_pl_alt, at='mid')
            if held_pl is None:
                return s.fail(why)
            dest_pl = dest_pl_alt
        
        # Put the plank down carefully across the pillars.
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None
