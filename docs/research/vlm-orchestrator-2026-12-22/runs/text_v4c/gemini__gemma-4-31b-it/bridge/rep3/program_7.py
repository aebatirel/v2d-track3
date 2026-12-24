from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (small blocks standing on end) and one plank (long flat block).
    2. Position the two pillars at a distance that the plank can span, 
       ensuring a clear gap of at least 4 cm.
    3. Lay the plank across the tops of the pillars.
    
    Design Choices:
    - C=[0.16, 0.0] is a stable center for the robot's reach.
    - D=0.08m ensures a gap of ~5cm (pillars are ~3cm wide), which is > 4cm requirement.
    - Use 'mid' grasp for pillars to maximize stability.
    - Use 'mid' grasp for the plank.
    - Plank identification: the longest part in the scene, regardless of whether it's labeled 'block' or 'tray'.
    - Pillars identification: the other two blocks.
    """
    
    # 1. Perception: Identify components
    with step(r, 'perception') as s:
        sc = see(r)
        if not sc.parts or len(sc.parts) < 3:
            # In case see() misses something or merges parts
            return s.fail('perception')
        
        # The plank is the longest part in the scene (can be 'block' or 'tray')
        plank = max(sc.parts, key=lambda p: p.length if p.length is not None else 0)
        
        # Pillars are the other parts (should be 2 blocks)
        pillars = [p for p in sc.parts if p != plank]
        if len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        # Store the height of pillars for plank placement. 
        # Use the average height or the max to be safe.
        h_pillar = (p1.top + p2.top) / 2

    # 2. Bridge Geometry Planning
    # C is the center of the bridge, V is the bridge axis (along Y)
    C = [0.16, 0.0]
    V = [0, 1]
    D = 0.08  # Center-to-center distance: Gap (~5cm) + Width (~3cm)
    
    # Target positions for the two pillars (along the Y axis)
    t1 = [C[0] - (D / 2) * V[0], C[1] - (D / 2) * V[1]]
    t2 = [C[0] + (D / 2) * V[0], C[1] + (D / 2) * V[1]]
    
    # Plank orientation: long axis along V (azimuth pi/2)
    az_u = math.atan2(V[1], V[0])

    # 3. Move Pillars into position
    # We move pillars first.
    pillar_targets = [(p1, t1), (p2, t2)]
    for i, (p_start, target) in enumerate(pillar_targets):
        with step(r, f'move_pillar_{i}') as s_move:
            # Re-scan to ensure we have the current positions of the blocks
            sc_curr = see(r)
            # Find the block nearest to where the pillar was originally
            target_p = sc_curr.find('block', near=p_start.center, within=0.05)
            if target_p is None:
                return s_move.fail('perception')
            
            # Place on the table (z=0)
            dest = place_at(target, z=0, descent_speed=0.01)
            
            # Grasp at mid-height for stability
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Compliant put to prevent toppling during release
            res = put(r, held, dest, compliant=True)
            if res:
                return s_move.fail(res)

    # 4. Place the plank across the pillars
    with step(r, 'place_plank') as s_plank:
        sc_final = see(r)
        # Identify the plank again from the updated scene (the longest part)
        all_parts = sc_final.all()
        if not all_parts:
            return s_plank.fail('perception')
        plank_final = max(all_parts, key=lambda p: p.length if p.length is not None else 0)
        
        # The plank's reference point (underside middle) goes to the height of the pillars.
        # orient=('axis', az_u) aligns the plank's long axis along the Y axis.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_u), 
            hover=h_pillar + 0.05, 
            descent_speed=0.01
        )
        
        # Grasp the plank at mid-height
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s_plank.fail(why)
        
        # Place the plank down slowly and compliantly to ensure it rests on both pillars without knocking them over
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)
            
    return None
