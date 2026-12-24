from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene based on geometric properties.
    Pillars are blocks (or misclassified lids) that are shorter than the plank.
    Plank is the block/lid with the largest length.
    """
    parts = sc.all()
    if len(parts) < 3:
        return None, None
    
    # The plank is the object with the largest length.
    plank = max(parts, key=lambda p: p.length if p.length else 0)
    
    # Pillars are the remaining objects. We filter for those that look like pillars.
    others = [p for p in parts if p != plank]
    # Sort by height (top) to find the tallest among the remaining parts.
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
    3. Position the two pillars upright at a distance of 10cm.
    4. Place the plank across the tops of the pillars.
    """
    
    # 1. Initial perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        pillars, plank = get_bridge_parts(sc)
        if pillars is None or plank is None:
            return s.fail('perception')
        
        # Store IDs to maintain identity across looks
        pillar_ids = [p.id for p in pillars]
        plank_id = plank.id
        s.note(pillars_ids=pillar_ids, plank_id=plank_id)

    # 2. Move the plank aside.
    # We move the plank to a fixed safe coordinate to avoid it being in the way of pillars.
    with step(r, 'move_plank_aside') as s:
        # Target a spot away from the central bridge building zone (x=0.18, y=0).
        pl_aside = place_at([0.12, 0.12], z=0.0)
        
        # Current look to get the part object
        sc_curr = see(r)
        curr_plank = sc_curr.get(plank_id)
        if curr_plank is None:
            # Fallback: find the longest part if ID is lost
            all_p = sc_curr.all()
            if not all_p: return s.fail('perception')
            curr_plank = max(all_p, key=lambda p: p.length if p.length else 0)
            
        held_pl, why = pick_for(r, curr_plank, pl_aside)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, pl_aside)
        if why:
            return s.fail(why)

    # Bridge configuration:
    # Pillars at (0.18, 0.05) and (0.18, -0.05). 
    # Distance = 10 cm. Pillar width ~3 cm. Clear gap ~ 7 cm (meets >= 4 cm).
    # x=0.18 is well within the reachable range for the SO-101.
    p_targets = [(0.18, 0.05), (0.18, -0.05)]
    
    # 3. Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            pillar_obj = sc_curr.get(pillar_ids[i])
            if pillar_obj is None:
                # Fallback: find a block near the pillar's expected initial location 
                # or just use a part that fits the size.
                candidates = sc_curr.all()
                # Filter for parts that are not the plank and are relatively tall
                pillar_candidates = [p for p in candidates if p.id != plank_id and p.top > 0.03]
                if not pillar_candidates:
                    return s.fail('perception')
                pillar_obj = pillar_candidates[0]

            # Align faces with X-axis to make the bridge stable.
            dest = place_at(p_targets[i], z=0.0, orient=('faces', 0.0))
            
            # Pick the pillar. Use a mid-height grasp.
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
        # Re-identify the plank using its ID.
        curr_plank = sc_final.get(plank_id)
        if curr_plank is None:
            all_p = sc_final.all()
            if not all_p: return s.fail('perception')
            curr_plank = max(all_p, key=lambda p: p.length if p.length else 0)
        
        # Midpoint between the two pillars.
        plank_target = (0.18, 0.0)
        
        # Determine height based on a placed pillar.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        if pillar_final is None:
            # Try to find any block near the target.
            pillar_final = sc_final.find('block', near=p_targets[1], within=0.05)
            
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the Y-axis (connecting the pillars).
        plank_orient = ('axis', math.pi / 2)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # Use at='mid' for the plank to avoid instability from 'lid' classification.
        held_pl, why = pick_for(r, curr_plank, dest_pl, at='mid')
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None

