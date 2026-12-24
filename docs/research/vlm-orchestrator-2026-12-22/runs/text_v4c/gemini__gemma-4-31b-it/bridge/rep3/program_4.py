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
    
    with step(r, 'perception') as s:
        sc = see(r)
        # Identify the plank: long (>10cm) and flat (<2cm).
        plank = None
        for p in sc.parts:
            if p.length > 0.10 and p.top < 0.025:
                plank = p
                break
        if plank is None:
            # Fallback: take the longest part as the plank.
            plank = max(sc.parts, key=lambda p: p.length if p.length is not None else 0)
        
        # Identify the pillars: parts that are not the plank and are relatively tall.
        # Pillars are 3.5-4.5cm tall; plank is 1.0-1.4cm tall.
        pillars = [p for p in sc.parts if p != plank and p.top > 0.03]
        if len(pillars) < 2:
            # Fallback: take any other parts as pillars.
            others = [p for p in sc.parts if p != plank]
            pillars = others[:2]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        # Pillar height is approx 4cm.
        h_pillar = (p1.top + p2.top) / 2

    # Bridge geometry planning
    # Goal: Clear gap G >= 4cm. Pillar width W is ~3cm. Center-to-center D = G + W.
    # We choose D = 8cm to safely meet requirements and ensure stable support.
    D = 0.08 
    
    # Determine bridge axis v based on initial pillar positions.
    pos1 = p1.center
    pos2 = p2.center
    diff = [pos2[0] - pos1[0], pos2[1] - pos1[1]]
    dist_init = math.sqrt(diff[0]**2 + diff[1]**2)
    v = [diff[0] / dist_init, diff[1] / dist_init]
    
    # Determine a target center C in a reliable reachable zone (approx 18 cm from base).
    C_init = [(pos1[0] + pos2[0]) / 2, (pos1[1] + pos2[1]) / 2]
    dist_C_init = math.sqrt(C_init[0]**2 + C_init[1]**2)
    # Normalize and scale to 18cm if initial center is too far or too close.
    C = [C_init[0] * (0.18 / dist_C_init), C_init[1] * (0.18 / dist_C_init)]
    
    # Target positions for pillars: symmetric about C along the axis v.
    t1 = [C[0] - (D / 2) * v[0], C[1] - (D / 2) * v[1]]
    t2 = [C[0] + (D / 2) * v[0], C[1] + (D / 2) * v[1]]
    
    # Move the pillars into position.
    for i, (p_init, target) in enumerate([(p1, t1), (p2, t2)]):
        with step(r, f'move_pillar_{i}') as s_move:
            # Re-see the scene before each pick to update part positions/kinds.
            sc_current = see(r)
            # Find the pillar that matches the intended one (nearest to previous known pos).
            target_p = sc_current.find('block', near=p_init.center, within=0.05)
            if target_p is None:
                # If not a 'block', look for any part near the position.
                target_p = sc_current.find(None, near=p_init.center, within=0.05)
            
            if target_p is None:
                return s_move.fail('perception')
            
            dest = place_at(target, z=0, descent_speed=0.01)
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Compliant put to avoid toppling.
            res = put(r, held, dest, compliant=True)
            if res:
                return s_move.fail(res)

    # Place the plank across the pillars.
    with step(r, 'place_plank') as s_plank:
        sc_final = see(r)
        # Re-identify the plank.
        plank_final = None
        for p in sc_final.parts:
            if p.length > 0.10 and p.top < 0.025:
                plank_final = p
                break
        if plank_final is None:
            plank_final = max(sc_final.parts, key=lambda p: p.length if p.length is not None else 0)
            
        # Calculate bridge azimuth.
        az_u = math.atan2(v[1], v[0])
        
        # The plank reference point (underside middle) goes to the height of pillars' tops.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_u), 
            hover=h_pillar + 0.06, 
            descent_speed=0.01
        )
        
        # Grasp the plank at mid-height.
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s_plank.fail(why)
        
        # Place the plank down slowly and compliantly.
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)
            
    return None

