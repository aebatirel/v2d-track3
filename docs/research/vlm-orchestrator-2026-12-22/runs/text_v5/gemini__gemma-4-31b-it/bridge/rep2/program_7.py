from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene based on geometric properties.
    Plank is the object with the largest length.
    Pillars are the two tallest remaining objects.
    """
    all_parts = sc.all()
    if len(all_parts) < 3:
        return None, None
    
    # The plank is expected to be the longest part.
    # We use all parts regardless of 'kind' in case the vision system mislabels it.
    plank = max(all_parts, key=lambda p: p.length if p.length else 0)
    
    # Pillars are the remaining objects.
    others = [p for p in all_parts if p != plank]
    # Sort by height (top) to identify pillars.
    sorted_others = sorted(others, key=lambda p: p.top if p.top else 0, reverse=True)
    pillars = sorted_others[:2]
    
    if len(pillars) < 2:
        return None, None
        
    return pillars, plank

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Identify the plank and two pillars.
    2. Move the plank to a safe, reachable spot to avoid collisions.
    3. Position the two pillars upright at a distance of 8cm.
    4. Place the plank across the tops of the pillars.
    """
    
    # 1. Initial perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        pillars, plank = get_bridge_parts(sc)
        if pillars is None or plank is None:
            return s.fail('perception')
        
        # Store references for identity tracking
        p1_ref, p2_ref = pillars[0], pillars[1]
        plank_ref = plank

    # 2. Move the plank aside to avoid collisions while positioning pillars.
    # The plank can be in the way of the pillar grasp/placement.
    with step(r, 'move_plank_aside') as s:
        # Move to a corner of the workspace.
        pl_aside = place_at([0.15, 0.15], z=0.0)
        
        sc_curr = see(r)
        curr_plank = sc_curr.get(plank_ref)
        if curr_plank is None:
            # Fallback: re-identify the longest block
            all_pts = sc_curr.all()
            if not all_pts: return s.fail('perception')
            curr_plank = max(all_pts, key=lambda p: p.length if p.length else 0)
            
        held_pl, why = pick_for(r, curr_plank, pl_aside)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, pl_aside)
        if why:
            return s.fail(why)

    # Bridge configuration:
    # Pillars at (0.16, 0.0) and (0.24, 0.0). 
    # Center distance = 8 cm. Pillar width ~3 cm. Clear gap ~ 5 cm (meets >= 4 cm).
    # This layout (along the X-axis) is generally more reachable for the robot.
    p_targets = [[0.16, 0.0], [0.24, 0.0]]
    p_refs = [p1_ref, p2_ref]
    
    # 3. Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            pillar_obj = sc_curr.get(p_refs[i])
            if pillar_obj is None:
                # Fallback: find a block near the target
                pillar_obj = sc_curr.find('block', near=p_targets[i], within=0.1)
                if pillar_obj is None:
                    # Final fallback: any block that isn't the plank
                    blocks = sc_curr.all('block')
                    if not blocks: return s.fail('perception')
                    pillar_obj = next((b for b in blocks if b.id != plank_ref.id), blocks[0])

            # Align faces with the axis for stability.
            dest = place_at(p_targets[i], z=0.0, orient=('faces', 0.0))
            
            # Use a mid-height grasp for stability.
            held, why = pick_for(r, pillar_obj, dest, at='mid')
            if held is None:
                return s.fail(why)
                
            # Use compliant=True to ensure it seats well without toppling.
            why = put(r, held, dest, compliant=True)
            if why:
                return s.fail(why)

    # 4. Place the plank across the pillars
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        # Re-identify the plank.
        curr_plank = sc_final.get(plank_ref)
        if curr_plank is None:
            all_pts = sc_final.all()
            if not all_pts: return s.fail('perception')
            curr_plank = max(all_pts, key=lambda p: p.length if p.length else 0)
        
        # Midpoint between the two pillars.
        plank_target = [0.20, 0.0]
        
        # Determine height based on a placed pillar's top.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        if pillar_final is None:
            pillar_final = sc_final.find('block', near=p_targets[1], within=0.05)
            
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the X-axis (az=0.0).
        # This should be more reachable than the previous Y-axis orientation.
        plank_orient = ('axis', 0.0)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # Use mid-height grasp.
        held_pl, why = pick_for(r, curr_plank, dest_pl, at='mid')
        if held_pl is None:
            return s.fail(why)
            
        # Put it down carefully.
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None
