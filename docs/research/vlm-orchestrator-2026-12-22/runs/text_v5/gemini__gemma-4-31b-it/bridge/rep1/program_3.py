from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (tall square blocks) and one plank (long flat block).
    2. Move the pillars to a stable distance from each other to ensure a gap >= 4 cm.
    3. Place the plank across the two pillars, ensuring it is level and spans both.
    """
    
    with step(r, 'initial_perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Pillars are standing on end (tall, ~4 cm), plank is lying flat (short, ~1 cm).
        sorted_blocks = sorted(blocks, key=lambda b: b.top, reverse=True)
        pillars = sorted_blocks[:2]
        plank = sorted_blocks[2]
        
        p1, p2 = pillars[0], pillars[1]
        
        # Use initial positions to define the bridge line.
        c1 = np.array(p1.center)
        c2 = np.array(p2.center)
        bridge_center = (c1 + c2) / 2.0
        
        axis_vec = c2 - c1
        axis_len = np.linalg.norm(axis_vec)
        if axis_len < 1e-3:
            return s.fail('perception')
        u = axis_vec / axis_len
        axis_az = math.atan2(u[1], u[0])
        
        # Target distance: 8 cm center-to-center.
        # With pillar widths ~3 cm, gap is ~5 cm (>= 4 cm).
        # With plank length 12-14 cm, the span is stable (half-dist 4 cm < half-len 6 cm).
        dist_half = 0.04 
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        s.note(bridge_center=bridge_center, axis_az=axis_az)

    # Move Pillars
    # Use a slow descent speed to prevent toppling the narrow pillars.
    for i, target_pos in enumerate([target_p1, target_p2]):
        pillar = pillars[i]
        with step(r, f'move_pillar_{i}') as s:
            # Place at z=0 (table top).
            dest = place_at(target_pos, z=0.0, descent_speed=0.01)
            
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
            
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # Re-perceive to get updated positions and heights for the plank placement.
    with step(r, 'final_perception') as s:
        sc = see(r)
        # Re-identify pillars based on id to ensure consistency.
        p1_now = sc.get(pillars[0])
        p2_now = sc.get(pillars[1])
        plank_now = sc.get(plank)
        
        if p1_now is None or p2_now is None or plank_now is None:
            return s.fail('perception')
        
        # Update bridge center and axis from actual placed positions.
        c1_now = np.array(p1_now.center)
        c2_now = np.array(p2_now.center)
        bridge_center = (c1_now + c2_now) / 2.0
        
        u_now = (c2_now - c1_now) / np.linalg.norm(c2_now - c1_now)
        axis_az = math.atan2(u_now[1], u_now[0])
        
        # Height is based on the average of the two pillars.
        pillar_height = (p1_now.top + p2_now.top) / 2.0
        
        s.note(bridge_center=bridge_center, axis_az=axis_az, pillar_height=pillar_height)

    # Place Plank
    with step(r, 'place_plank') as s:
        # The plank's reference point is its underside.
        # We place it at the height of the pillars' tops.
        # Orientation: aligned with the bridge axis.
        dest_plank = place_at(
            bridge_center, 
            z=pillar_height, 
            orient=('axis', axis_az),
            descent_speed=0.005 # Very slow to avoid knocking pillars over
        )
        
        # Pick the plank for this destination.
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
            
        # Put the plank down across the pillars.
        # relax=True reduces the downward force at the end of the motion.
        why = put(r, held, dest_plank, relax=True)
        if why:
            return s.fail(why)

    # Final check for logging.
    with step(r, 'final_check') as s:
        check_in(r, 'block', place_at(bridge_center, z=pillar_height))
        
    return None
