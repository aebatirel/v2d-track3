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
    - Fixed target area (C=[0.18, 0.0], V=[0, 1]) to ensure reachability.
    - D=0.075m ensures a gap of ~4.5cm (since pillars are ~3cm wide).
    - Use compliant put for all placements to prevent toppling.
    - Identify the plank as the longest part; pillars are the others.
    """
    
    # 1. Perception: Identify components
    with step(r, 'perception') as s:
        sc = see(r)
        if not sc.parts:
            return s.fail('perception')
        
        # The plank is the longest part in the scene
        plank = max(sc.parts, key=lambda p: p.length if p.length is not None else 0)
        
        # Pillars are the other parts (expecting 2)
        pillars = [p for p in sc.parts if p != plank]
        if len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        # Store height of pillars for plank placement
        h_pillar = (p1.top + p2.top) / 2

    # 2. Bridge Geometry Planning
    # C is the center of the bridge, V is the bridge axis (along Y)
    C = [0.18, 0.0]
    V = [0, 1]
    D = 0.075  # Center-to-center distance: Gap (~4.5cm) + Width (~3cm)
    
    # Target positions for the two pillars
    t1 = [C[0] - (D / 2) * V[0], C[1] - (D / 2) * V[1]]
    t2 = [C[0] + (D / 2) * V[0], C[1] + (D / 2) * V[1]]
    
    # Plank orientation: axis along V
    az_u = math.atan2(V[1], V[0])

    # 3. Move Pillars into position
    pillar_targets = [(p1, t1), (p2, t2)]
    for i, (p_start, target) in enumerate(pillar_targets):
        with step(r, f'move_pillar_{i}') as s_move:
            # Re-scan to ensure we have current positions
            sc_curr = see(r)
            # Find the part closest to the initial pillar's position
            target_p = sc_curr.find(None, near=p_start.center, within=0.05)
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
        # Find the plank again in the updated scene
        plank_final = max(sc_final.parts, key=lambda p: p.length if p.length is not None else 0)
        
        # The plank's reference point (underside middle) goes to h_pillar.
        # orient=('axis', az_u) aligns the plank length along the Y axis.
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
        
        # Place the plank down slowly and compliantly to ensure it rests on both pillars
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)
            
    return None
