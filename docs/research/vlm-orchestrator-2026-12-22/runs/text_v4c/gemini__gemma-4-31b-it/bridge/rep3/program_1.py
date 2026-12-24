from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (small blocks) and one plank (long block).
    2. Move the two pillars closer to each other to create a span the plank can bridge,
       ensuring a clear gap of at least 4 cm.
    3. Place the plank across the tops of the two pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # The pillars and plank are described as blocks. 
        # We identify the plank as the longest part and the pillars as the other two.
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Sort by length (descending) to separate the plank from pillars
        sorted_parts = sorted(all_parts, key=lambda p: p.length if p.length is not None else 0, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        
        # Verify that the plank is actually longer than the pillars
        if plank.length < p1.length * 2:
            return s.fail('perception')

    # Plan the bridge geometry
    # Pillars: ~3cm square. Plank: 12-14cm long.
    # Target: clear gap G >= 4cm. 
    # Let pillar width be W. Center-to-center distance D = G + W.
    # With W ~ 0.03m and G = 0.045m, D = 0.075m.
    D = 0.075 
    
    # Use the current axis between the pillars to define the bridge
    pos1 = p1.center
    pos2 = p2.center
    C = [(pos1[0] + pos2[0]) / 2, (pos1[1] + pos2[1]) / 2]
    
    diff = [pos2[0] - pos1[0], pos2[1] - pos1[1]]
    dist = math.sqrt(diff[0]**2 + diff[1]**2)
    v = [diff[0] / dist, diff[1] / dist]
    
    # Target positions for pillars: shifted from center C along the bridge axis v
    t1 = [C[0] - (D / 2) * v[0], C[1] - (D / 2) * v[1]]
    t2 = [C[0] + (D / 2) * v[0], C[1] + (D / 2) * v[1]]
    
    # Move the pillars
    for p, target in [(p1, t1), (p2, t2)]:
        with step(r, f'move_pillar_{p.kind}') as s:
            # Pillars are standing on end; reference point is the bottom center.
            # We pick them from the top and place them back upright.
            dest = place_at(target, z=0)
            held, why = pick_for(r, p, dest)
            if held is None:
                return s.fail(why)
            
            res = put(r, held, dest)
            if res:
                return s.fail(res)

    # Place the plank across the pillars
    with step(r, 'place_plank') as s:
        # Heights of pillars: use the average 'top' measurement
        h_pillar = (p1.top + p2.top) / 2
        
        # Plank needs to be centered at C, at height h_pillar, 
        # oriented along the bridge axis v.
        az_u = math.atan2(v[1], v[0])
        dest_plank = place_at(C, z=h_pillar, orient=('axis', az_u))
        
        held, why = pick_for(r, plank, dest_plank)
        if held is None:
            return s.fail(why)
        
        res = put(r, held, dest_plank)
        if res:
            return s.fail(res)
            
    return None

