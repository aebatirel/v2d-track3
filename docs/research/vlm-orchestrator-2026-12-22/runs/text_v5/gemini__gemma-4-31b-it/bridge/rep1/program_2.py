from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (tall square blocks) and one plank (long flat block).
    2. Move the pillars to a distance of 10 cm center-to-center to ensure a gap >= 4 cm.
    3. Place the plank across the two pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Pillars are identical wooden blocks standing on end (tall).
        # Plank is a long flat block lying flat (short).
        # Identify them by their top height.
        sorted_blocks = sorted(blocks, key=lambda b: b.top, reverse=True)
        pillars = sorted_blocks[:2]
        plank = sorted_blocks[2]
        
        p1, p2 = pillars[0], pillars[1]
        
        # Determine bridge center and axis based on current positions.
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
        
        # Target pillar positions: 10 cm apart (center-to-center).
        # Pillars are ~3 cm wide, so gap will be ~7 cm, well above the 4 cm minimum.
        dist_half = 0.05 
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        # Height of the pillars (average of the two for robustness).
        pillar_height = (p1.top + p2.top) / 2.0
        
        s.note(bridge_center=bridge_center, axis_az=axis_az, pillar_height=pillar_height)

    # Move Pillars
    # Use a slower descent speed to prevent toppling the light, narrow pillars.
    for i, target_pos in enumerate([target_p1, target_p2]):
        pillar = pillars[i]
        with step(r, f'move_pillar_{i}') as s:
            # place_at for the pillar's base on the table.
            dest = place_at(target_pos, z=0.0, descent_speed=0.01)
            
            # Grasp mid-height (auto) for stability during transport.
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
            
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # Place Plank
    with step(r, 'place_plank') as s:
        # The plank's reference point is its underside.
        # We place it at the height of the pillars' tops.
        # Orientation: aligned with the bridge axis.
        dest_plank = place_at(
            bridge_center, 
            z=pillar_height, 
            orient=('axis', axis_az),
            descent_speed=0.01
        )
        
        # Pick the plank for this destination.
        held, why = pick_for(r, plank, dest_plank)
        if held is None:
            return s.fail(why)
            
        # Put the plank down across the pillars.
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    # Final check for logging purposes.
    with step(r, 'final_check') as s:
        # Look for the plank resting on the pillars.
        check_in(r, 'block', place_at(bridge_center, z=pillar_height))
        
    return None
