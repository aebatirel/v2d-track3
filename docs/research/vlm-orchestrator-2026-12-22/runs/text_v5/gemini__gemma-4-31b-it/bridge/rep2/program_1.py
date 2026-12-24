from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge from two pillars and a plank.
    
    Plan:
    1. Identify pillars and plank.
    2. Move the plank to a safe 'aside' position to avoid collisions while moving pillars.
    3. Position the two pillars at a fixed distance (12 cm) from each other.
    4. Place the plank across the tops of the pillars.
    """
    
    # Identification phase
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Pillars are the tallest blocks (3.5-4.5 cm), plank is the shortest (1.0-1.4 cm)
        sorted_blocks = sorted(blocks, key=lambda b: b.top, reverse=True)
        pillars = sorted_blocks[:2]
        plank = sorted_blocks[-1]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        s.note(num_blocks=len(blocks), pillars_ids=[p.id for p in pillars], plank_id=plank.id)

    # Move the plank aside first to clear the workspace
    with step(r, 'move_plank_aside') as s:
        # Find a spot about 10 cm away from the plank's current center
        pl_aside = place_aside(r, plank, dist=0.1, scene=sc)
        if pl_aside is None:
            return s.fail('unreachable')
        
        held_pl, why = pick_for(r, plank, pl_aside)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, pl_aside)
        if why:
            return s.fail(why)

    # Define target positions for pillars
    # Center point (0.18, 0) is well within SO-101 workspace (12-25 cm)
    # We place pillars 12 cm apart: (0.18, 0.06) and (0.18, -0.06)
    # This ensures the gap (d - pillar_width) is approx 12 - 3 = 9 cm, which is >= 4 cm.
    # The plank length (~13 cm) will span this distance (12 cm < 13 cm).
    p1_target_xy = (0.18, 0.06)
    p2_target_xy = (0.18, -0.06)
    
    for i, p_part in enumerate(pillars):
        target_xy = p1_target_xy if i == 0 else p2_target_xy
        with step(r, f'place_pillar_{i+1}') as s:
            # Pillars are standing, so z=0.0. align faces to 0 rad for consistency.
            dest = place_at(target_xy, z=0.0, orient=('faces', 0.0))
            
            # Re-see to ensure we have the most current position of the pillar
            sc_curr = see(r)
            p_curr = sc_curr.get(p_part)
            if p_curr is None:
                return s.fail('perception')
            
            held, why = pick_for(r, p_curr, dest)
            if held is None:
                return s.fail(why)
                
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # Final phase: Place the plank across the pillars
    with step(r, 'place_plank') as s:
        # Get current scene to find the plank and update pillar heights
        sc_final = see(r)
        pl_curr = sc_final.get(plank)
        p1_curr = sc_final.get(pillars[0])
        
        if pl_curr is None or p1_curr is None:
            return s.fail('perception')
        
        # Plank target: midpoint between pillars, height equal to pillar top
        # Orientation: axis along the line connecting pillars (y-axis, azimuth pi/2)
        plank_center = (0.18, 0.0)
        plank_z = p1_curr.top
        plank_orient = ('axis', math.pi / 2)
        
        dest_pl = place_at(plank_center, z=plank_z, orient=plank_orient)
        
        held_pl, why = pick_for(r, pl_curr, dest_pl)
        if held_pl is None:
            return s.fail(why)
            
        why = put(r, held_pl, dest_pl)
        if why:
            return s.fail(why)

    return None
