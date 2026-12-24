from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (smaller blocks) and one plank (larger block).
    2. Move the pillars to a suitable distance (8 cm center-to-center).
    3. Place the plank across the two pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Pillars are identical square blocks standing on end, 
        # plank is a long flat block lying flat.
        # Identify them by their size (length of the top face).
        sorted_blocks = sorted(blocks, key=lambda b: b.length)
        pillars = sorted_blocks[:2]
        plank = sorted_blocks[2]
        
        p1, p2 = pillars[0], pillars[1]
        
        # Determine bridge center and axis.
        # The pillars are already standing; we move them closer to each other.
        c1 = np.array(p1.center)
        c2 = np.array(p2.center)
        bridge_center = (c1 + c2) / 2.0
        
        # Axis along the line connecting the pillars.
        axis_vec = c2 - c1
        axis_len = np.linalg.norm(axis_vec)
        if axis_len < 1e-3:
            return s.fail('perception')
        u = axis_vec / axis_len
        axis_az = math.atan2(u[1], u[0])
        
        # Target pillar positions: 8 cm apart (gap = 8 - 3 = 5 cm >= 4 cm).
        dist_half = 0.04
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        # Height of the pillars (measured from the top of one of them).
        # Both are identical, so we take the first one.
        pillar_height = p1.top
        
        s.note(bridge_center=bridge_center, axis_az=axis_az, pillar_height=pillar_height)

    # Move Pillars
    for i, target_pos in enumerate([target_p1, target_p2]):
        pillar = pillars[i]
        with step(r, f'move_pillar_{i}') as s:
            # Pick the pillar for its new location.
            # We grasp from the top to keep it upright.
            dest = place_at(target_pos, z=0.0)
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
            
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # Place Plank
    with step(r, 'place_plank') as s:
        # We want the plank to be centered at the bridge center, 
        # oriented along the bridge axis, and resting on the pillars.
        # Reference point (underside) should be at the height of the pillar tops.
        # We use 'axis' orientation to align the plank's long side with the bridge axis.
        dest_plank = place_at(
            bridge_center, 
            z=pillar_height, 
            orient=('axis', axis_az)
        )
        
        # Pick the plank for this destination.
        held, why = pick_for(r, plank, dest_plank)
        if held is None:
            return s.fail(why)
            
        # Put the plank down across the pillars.
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    # Final check (optional but good for logging).
    with step(r, 'final_check') as s:
        check_in(r, 'block', place_at(bridge_center, z=pillar_height))
        
    return None

