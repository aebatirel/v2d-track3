from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (small blocks) and one plank (long block/tray).
    2. Move the two pillars closer to each other to create a span the plank can bridge,
       ensuring a clear gap of at least 4 cm.
    3. Place the plank across the tops of the two pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # The plank might be seen as a 'block' or 'tray' because it's long and low.
        # Pillars are blocks standing on end.
        all_candidates = sc.all('block') + sc.all('tray')
        if len(all_candidates) < 3:
            return s.fail('perception')
        
        # Plank is the longest part.
        sorted_parts = sorted(all_candidates, key=lambda p: p.length if p.length is not None else 0, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # To ensure pick_for treats the plank as a solid object rather than a container, 
        # we treat it as a 'block'.
        plank.kind = 'block'
        
        p1, p2 = pillars[0], pillars[1]
        # Pillar height is roughly the same; use average.
        h_pillar = (p1.top + p2.top) / 2

    # Plan bridge geometry
    # Pillar width W is ~3cm. Goal: Clear gap G >= 4cm.
    # Center-to-center distance D = G + W.
    # We choose D = 8cm to safely exceed the gap requirement while ensuring the 
    # plank (12-14cm) spans it with plenty of support on each side.
    D = 0.08 
    
    # Use initial pillar positions to define bridge center C and axis v.
    pos1 = p1.center
    pos2 = p2.center
    C = [(pos1[0] + pos2[0]) / 2, (pos1[1] + pos2[1]) / 2]
    
    diff = [pos2[0] - pos1[0], pos2[1] - pos1[1]]
    dist = math.sqrt(diff[0]**2 + diff[1]**2)
    v = [diff[0] / dist, diff[1] / dist]
    
    # Target positions for pillars: symmetric about C along the bridge axis v.
    t1 = [C[0] - (D / 2) * v[0], C[1] - (D / 2) * v[1]]
    t2 = [C[0] + (D / 2) * v[0], C[1] + (D / 2) * v[1]]
    
    # Move the pillars into position.
    # Use at='mid' for pillars to be more robust to slight tilts during pick_for.
    # Use compliant=True and a slow descent to prevent toppling on set-down.
    for p, target in [(p1, t1), (p2, t2)]:
        with step(r, 'move_pillar') as s_move:
            dest = place_at(target, z=0, descent_speed=0.01)
            held, why = pick_for(r, p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            res = put(r, held, dest, compliant=True)
            if res:
                return s_move.fail(res)

    # Place the plank across the pillars.
    with step(r, 'place_plank') as s_plank:
        # Calculate azimuth of the bridge axis.
        az_u = math.atan2(v[1], v[0])
        
        # The plank's reference point is the middle of its underside.
        # We place it at the height of the pillars' tops.
        # Use a higher hover and slower descent to avoid knocking over pillars.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_u), 
            hover=h_pillar + 0.06, 
            descent_speed=0.01
        )
        
        # Grasp the plank across its width at mid-height.
        held, why = pick_for(r, plank, dest_plank, at='mid')
        if held is None:
            return s_plank.fail(why)
        
        # Put the plank down slowly and compliantly.
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)
            
    return None
