from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (small blocks standing on end) and one plank (long flat block).
    2. Position the two pillars at a distance that the plank can span, 
       ensuring a clear gap of at least 4 cm.
    3. Lay the plank across the tops of the pillars.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the plank: could be seen as 'tray' or 'block'
        plank = None
        for p in sc.parts:
            if (p.kind == 'tray' or p.kind == 'block') and p.length > 0.10 and p.top < 0.025:
                plank = p
                break
        if plank is None:
            # Fallback: take the longest part available
            if not sc.parts: 
                return s.fail('perception')
            plank = max(sc.parts, key=lambda p: p.length if p.length is not None else 0)
        
        # Identify the pillars: blocks that are relatively tall (>3cm)
        pillars = [p for p in sc.parts if p != plank and p.top > 0.03]
        if len(pillars) < 2:
            # Fallback: look for any other blocks that might be the pillars
            others = [p for p in sc.parts if p != plank and p.kind == 'block']
            pillars = others[:2]
            
        if len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        # Average height of pillars for the plank placement
        h_pillar = (p1.top + p2.top) / 2

    # 2. Bridge Geometry Planning
    # Goal: Gap >= 4cm. Pillar width is ~3cm. 
    # Center-to-center D = Gap + Width. We use 7.5cm for a safe margin.
    D = 0.075 
    
    # Determine bridge axis v based on initial pillar positions
    pos1, pos2 = p1.center, p2.center
    dx, dy = pos2[0] - pos1[0], pos2[1] - pos1[1]
    dist_init = math.sqrt(dx**2 + dy**2)
    v = [dx / dist_init, dy / dist_init]
    
    # Determine a target center C in a reliable reachable zone (~17 cm from base)
    mid_init = [(pos1[0] + pos2[0]) / 2, (pos1[1] + pos2[1]) / 2]
    dist_mid = math.sqrt(mid_init[0]**2 + mid_init[1]**2)
    C = [mid_init[0] * (0.17 / dist_mid), mid_init[1] * (0.17 / dist_mid)]
    
    # Target positions for pillars symmetric about C
    t1 = [C[0] - (D / 2) * v[0], C[1] - (D / 2) * v[1]]
    t2 = [C[0] + (D / 2) * v[0], C[1] + (D / 2) * v[1]]
    
    # 3. Move Pillars into position
    for i, (p_start, target) in enumerate([(p1, t1), (p2, t2)]):
        with step(r, f'move_pillar_{i}') as s_move:
            # Re-scan to update positions before picking
            sc_curr = see(r)
            # Find the part closest to the expected starting position
            target_p = sc_curr.find(None, near=p_start.center, within=0.05)
            if target_p is None:
                return s_move.fail('perception')
            
            dest = place_at(target, z=0, descent_speed=0.01)
            # Use mid-height grasp for stability
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Compliant put to avoid toppling the pillar
            res = put(r, held, dest, compliant=True)
            if res:
                return s_move.fail(res)

    # 4. Place the plank across the pillars
    with step(r, 'place_plank') as s_plank:
        sc_final = see(r)
        # Re-identify the plank in the current scene
        plank_final = None
        for p in sc_final.parts:
            if (p.kind == 'tray' or p.kind == 'block') and p.length > 0.10 and p.top < 0.025:
                plank_final = p
                break
        if plank_final is None:
            if not sc_final.parts: return s_plank.fail('perception')
            plank_final = max(sc_final.parts, key=lambda p: p.length if p.length is not None else 0)
            
        # Plank orientation: axis along v
        az_u = math.atan2(v[1], v[0])
        
        # The plank's reference point (underside middle) goes to the height of the pillars' tops.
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
        
        # Place the plank down slowly and compliantly
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)
            
    return None
