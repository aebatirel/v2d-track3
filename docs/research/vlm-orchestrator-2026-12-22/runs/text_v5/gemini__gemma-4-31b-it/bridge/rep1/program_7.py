from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Strategy:
    1. Identify pillars (tall blocks) and the plank (flat block) by height.
    2. Move the plank to a safe area far from the pillars to prevent collisions and occlusion.
    3. Move the two pillars to a stable distance (8 cm center-to-center) to ensure a gap >= 4 cm
       and that the plank (12-14 cm) can span both.
    4. Use a slow descent and compliance (relax=True) to keep pillars upright.
    5. Recalculate the bridge axis from the final pillar positions.
    6. Place the plank across the two pillars.
    """

    def identify_parts(scene):
        """Identify pillars and plank. Pillars are the tallest, plank is the shortest."""
        # We use all parts detected in the scene to be robust to kind misidentification.
        candidates = scene.parts
        if len(candidates) < 3:
            return None, None, None
        
        # Sort by height (top attribute). Tallest two are pillars, shortest is the plank.
        sorted_parts = sorted(candidates, key=lambda p: p.top, reverse=True)
        return sorted_parts[0], sorted_parts[1], sorted_parts[2]

    # Initial Perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        p1, p2, plank = identify_parts(sc)
        if p1 is None:
            return s.fail('perception')
        
        # Define the bridge axis based on current pillar positions.
        c1 = np.array(p1.center)
        c2 = np.array(p2.center)
        bridge_center = (c1 + c2) / 2.0
        
        axis_vec = c2 - c1
        axis_len = np.linalg.norm(axis_vec)
        if axis_len < 1e-3:
            return s.fail('perception')
        u = axis_vec / axis_len
        
        # Target center-to-center distance: 8 cm.
        # Pillar width is ~3cm, so gap is ~5cm (meets the >= 4cm requirement).
        # Plank length is 12-14cm, so 8cm is stable (8 + 3 < 12).
        dist_half = 0.04 
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        s.note(bridge_center=bridge_center, axis_az=math.atan2(u[1], u[0]))

    # Move Plank out of the way first to prevent collisions during pillar setup.
    # Crucial: use clear_r to avoid placing the plank on top of or near a pillar.
    with step(r, 'clear_plank') as s:
        safe_place = place_aside(r, plank, dist=0.15, scene=sc, clear_r=0.05)
        if safe_place is None:
            return s.fail('perception')
        
        held, why = pick_for(r, plank, safe_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, safe_place)
        if why:
            return s.fail(why)

    # Move Pillars
    pillars = [p1, p2]
    targets = [target_p1, target_p2]
    for i in range(2):
        with step(r, f'move_pillar_{i}') as s:
            # Refresh look to handle identity shifts or movements.
            sc_update = see(r)
            pillar = sc_update.get(pillars[i])
            if pillar is None:
                # Fallback: find the closest block to the expected initial position.
                pillar = sc_update.find('block', near=pillars[i].center, within=0.05)
                if pillar is None:
                    return s.fail('perception')
            
            target_pos = targets[i]
            # Use a slow descent speed and relax=True to keep the light pillars from toppling.
            dest = place_at(target_pos, z=0.0, descent_speed=0.01)
            
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
            
            why = put(r, held, dest, relax=True)
            if why:
                return s.fail(why)

    # Final perception to calculate the exact axis and height for the plank.
    with step(r, 'final_perception') as s:
        sc_final = see(r)
        
        # Find the two pillars (tallest) and the plank (shortest).
        p1_now, p2_now, plank_now = identify_parts(sc_final)
        if p1_now is None:
            return s.fail('perception')
        
        # Recalculate the actual bridge center and axis from the placed pillars.
        c1_now = np.array(p1_now.center)
        c2_now = np.array(p2_now.center)
        actual_bridge_center = (c1_now + c2_now) / 2.0
        u_now = (c2_now - c1_now) / np.linalg.norm(c2_now - c1_now)
        actual_axis_az = math.atan2(u_now[1], u_now[0])
        # Average top height of pillars for the plank's reference point (underside).
        pillar_height = (p1_now.top + p2_now.top) / 2.0
        
        s.note(bridge_center=actual_bridge_center, axis_az=actual_axis_az, pillar_height=pillar_height)

    # Place Plank across the pillars.
    with step(r, 'place_plank') as s:
        # Reference point for a flat block is the middle of its underside.
        dest_plank = place_at(
            actual_bridge_center, 
            z=pillar_height, 
            orient=('axis', actual_axis_az),
            descent_speed=0.005 # Very slow to avoid disturbing pillars
        )
        
        # Pick the plank for this destination.
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
            
        # Put the plank down across the pillars.
        why = put(r, held, dest_plank, relax=True)
        if why:
            return s.fail(why)

    return None

