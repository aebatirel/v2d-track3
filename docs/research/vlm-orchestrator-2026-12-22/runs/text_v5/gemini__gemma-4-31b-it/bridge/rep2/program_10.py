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
    # We search all parts regardless of 'kind' because the plank 
    # might be misclassified as a tray or lid.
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
    2. Position the two pillars upright at a fixed distance (8cm) to ensure a >4cm gap.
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
    # Positions chosen to be well within the SO-101 reachable workspace (12-25cm).
    # Pillar 1 at 16cm, Pillar 2 at 24cm from base axis.
    # Distance = 8 cm. Since pillars are ~3cm wide, the clear gap is ~5cm (> 4cm).
    p_targets = [[0.16, 0.0], [0.24, 0.0]]
    p_refs = [p1_ref, p2_ref]
    
    # 2. Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            pillar_obj = sc_curr.get(p_refs[i])
            if pillar_obj is None:
                # Fallback if identity lost: find any block near the target or the tallest remaining block
                pillar_obj = sc_curr.find('block', near=p_targets[i], within=0.1)
                if pillar_obj is None:
                    all_blocks = sc_curr.all('block')
                    if not all_blocks:
                        return s.fail('perception')
                    # The plank is the longest; take the tallest of the others
                    curr_plank = max(all_blocks, key=lambda p: p.length if p.length else 0)
                    others = [b for b in all_blocks if b != curr_plank]
                    if not others:
                        return s.fail('perception')
                    pillar_obj = max(others, key=lambda p: p.top if p.top else 0)
            
            if pillar_obj is None:
                return s.fail('perception')

            # Align sides with the X-axis for stability.
            # We place the pillars on the table (z=0.0).
            dest = place_at(p_targets[i], z=0.0, orient=('faces', 0.0))
            
            # Pick the pillar by its middle height for stability.
            held, why = pick_for(r, pillar_obj, dest, at='mid')
            if held is None:
                return s.fail(why)
                
            # Use compliant descent to prevent toppling during placement.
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
        plank_target = [0.20, 0.0]
        
        # Get the top height of one of the placed pillars.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        if pillar_final is None:
            pillar_final = sc_final.find('block', near=p_targets[1], within=0.05)
        
        # Target z is the top of the pillars.
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the X-axis (az=0.0).
        plank_orient = ('axis', 0.0)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # Pick the plank mid-height.
        held_pl, why = pick_for(r, curr_plank, dest_pl, at='mid')
        if held_pl is None:
            # If unreachable at [0.20, 0.0], try a small shift in Y to avoid singularity.
            dest_pl_alt = place_at([0.20, 0.02], z=plank_z, orient=plank_orient)
            held_pl, why = pick_for(r, curr_plank, dest_pl_alt, at='mid')
            if held_pl is None:
                return s.fail(why)
            dest_pl = dest_pl_alt
        
        # Put the plank down carefully across the pillars.
        # compliant=True can help if the plank hits the pillar edges during descent.
        why = put(r, held_pl, dest_pl, compliant=True)
        if why:
            return s.fail(why)

    return None

