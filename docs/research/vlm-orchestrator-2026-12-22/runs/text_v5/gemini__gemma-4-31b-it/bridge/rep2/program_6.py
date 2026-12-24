from lib5 import *
import math

def get_bridge_parts(sc):
    """
    Identify pillars and plank from a scene based on geometric properties.
    Pillars are blocks that are shorter than the plank.
    Plank is the block with the largest length.
    """
    blocks = sc.all('block')
    if len(blocks) < 3:
        # Fallback: try all parts if not enough 'block' types
        blocks = sc.all()
    
    if len(blocks) < 3:
        return None, None
    
    # The plank is the object with the largest length.
    plank = max(blocks, key=lambda p: p.length if p.length else 0)
    
    # Pillars are the remaining objects.
    others = [p for p in blocks if p != plank]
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
    3. Position the two pillars upright at a distance of 8cm (gap ~ 5cm).
    4. Place the plank across the tops of the pillars.
    """
    
    # 1. Initial perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        pillars, plank = get_bridge_parts(sc)
        if pillars is None or plank is None:
            return s.fail('perception')
        
        # Store Part objects to maintain identity using scene.get(part)
        p1_ref, p2_ref = pillars[0], pillars[1]
        plank_ref = plank
        s.note(p1_id=p1_ref.id, p2_id=p2_ref.id, plank_id=plank_ref.id)

    # 2. Move the plank aside to avoid collisions while positioning pillars.
    # Reachable range: 12-25 cm. (0.12, 0.15) is approx 19 cm.
    with step(r, 'move_plank_aside') as s:
        pl_aside = place_at([0.12, 0.15], z=0.0)
        
        sc_curr = see(r)
        curr_plank = sc_curr.get(plank_ref)
        if curr_plank is None:
            # Fallback to find the longest block
            blocks = sc_curr.all('block')
            if not blocks: return s.fail('perception')
            curr_plank = max(blocks, key=lambda p: p.length if p.length else 0)
            
        held_pl, why = pick_for(r, curr_plank, pl_aside)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, pl_aside)
        if why:
            return s.fail(why)

    # Bridge configuration:
    # Pillars at (0.20, 0.04) and (0.20, -0.04). 
    # Center distance = 8 cm. Pillar width ~3 cm. Clear gap ~ 5 cm (meets >= 4 cm).
    # x=0.20 is well within reachable range.
    p_targets = [(0.20, 0.04), (0.20, -0.04)]
    p_refs = [p1_ref, p2_ref]
    
    # 3. Position the pillars
    for i in range(2):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            pillar_obj = sc_curr.get(p_refs[i])
            if pillar_obj is None:
                # Fallback: find any block near target or just a reasonable block
                candidates = sc_curr.all('block')
                if not candidates: return s.fail('perception')
                # Try to find one that isn't the plank
                pillar_obj = None
                for c in candidates:
                    if c.id != plank_ref.id:
                        pillar_obj = c
                        break
                if pillar_obj is None: pillar_obj = candidates[0]

            # Align faces with axes for stability.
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
        # Re-identify the plank using the stored Part object reference.
        curr_plank = sc_final.get(plank_ref)
        if curr_plank is None:
            blocks = sc_final.all('block')
            if not blocks: return s.fail('perception')
            curr_plank = max(blocks, key=lambda p: p.length if p.length else 0)
        
        # Midpoint between the two pillars.
        plank_target = (0.20, 0.0)
        
        # Determine height based on a placed pillar.
        pillar_final = sc_final.find('block', near=p_targets[0], within=0.05)
        if pillar_final is None:
            pillar_final = sc_final.find('block', near=p_targets[1], within=0.05)
            
        plank_z = pillar_final.top if pillar_final else 0.04
        
        # Orient the plank's long axis along the Y-axis (connecting the pillars).
        plank_orient = ('axis', math.pi / 2)
        dest_pl = place_at(plank_target, z=plank_z, orient=plank_orient)
        
        # Use mid-height grasp.
        held_pl, why = pick_for(r, curr_plank, dest_pl, at='mid')
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None

