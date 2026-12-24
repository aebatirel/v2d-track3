from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Strategy:
    1. Identify the two pillars (tall blocks) and the plank (flat block) by height.
    2. Move the plank to a safe area far from the pillars to prevent collisions.
    3. Place the two pillars at a stable center-to-center distance (7.5 cm) to ensure
       a gap >= 4 cm (since pillars are ~3 cm wide) and that the plank (12-14 cm) can span both.
    4. Use very slow descent and compliance (relax=True) to keep the light pillars upright.
    5. Recalculate the bridge axis from the actual final pillar positions.
    6. Place the plank across the two pillars.
    """

    def identify_parts(scene):
        """Identify pillars and plank. Pillars are the tallest, plank is the shortest."""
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
        
        # Calculate bridge center and axis based on initial positions for the goal.
        c1 = np.array(p1.center)
        c2 = np.array(p2.center)
        bridge_center = (c1 + c2) / 2.0
        
        axis_vec = c2 - c1
        axis_len = np.linalg.norm(axis_vec)
        if axis_len < 1e-3:
            return s.fail('perception')
        u = axis_vec / axis_len
        
        # Target center-to-center distance: 7.5 cm.
        # Pillar width ~3cm -> gap ~4.5cm (>= 4cm requirement).
        # Plank length 12-14cm -> overlap ~2.5-3cm on each side (stable).
        dist_half = 0.0375 
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        s.note(bridge_center=bridge_center, axis_az=math.atan2(u[1], u[0]))

    # Move Plank out of the way first.
    with step(r, 'clear_plank') as s:
        # Use a smaller distance for place_aside to increase success probability.
        safe_place = place_aside(r, plank, dist=0.10, scene=sc, clear_r=0.05)
        if safe_place is None:
            # Fallback to a fixed coordinate if place_aside fails.
            # Coordinate [0.15, 0.12] is usually reachable and clear.
            safe_place = place_at(np.array([0.15, 0.12]), z=0.0)
        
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
            sc_update = see(r)
            pillar = sc_update.get(pillars[i])
            if pillar is None:
                # Fallback: find the closest block to the expected initial position.
                pillar = sc_update.find('block', near=pillars[i].center, within=0.05)
                if pillar is None:
                    return s.fail('perception')
            
            target_pos = targets[i]
            # Pillars are very light and top-heavy; we use an extremely slow descent speed
            # and relax=True to prevent them from toppling upon release.
            dest = place_at(target_pos, z=0.0, descent_speed=0.005)
            
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
            
            why = put(r, held, dest, relax=True, wait=0.5)
            if why:
                return s.fail(why)

    # Final perception to calculate the exact axis and height for the plank.
    with step(r, 'final_perception') as s:
        sc_final = see(r)
        
        # Find the two pillars and the plank.
        p1_now, p2_now, plank_now = identify_parts(sc_final)
        if p1_now is None:
            return s.fail('perception')
        
        # Recalculate axis and center from the placed pillars.
        c1_now = np.array(p1_now.center)
        c2_now = np.array(p2_now.center)
        actual_bridge_center = (c1_now + c2_now) / 2.0
        u_now = (c2_now - c1_now) / np.linalg.norm(c2_now - c1_now)
        actual_axis_az = math.atan2(u_now[1], u_now[0])
        
        # Reference point for the plank is its underside.
        # Height is the average top of the pillars.
        pillar_height = (p1_now.top + p2_now.top) / 2.0
        
        s.note(bridge_center=actual_bridge_center, axis_az=actual_axis_az, pillar_height=pillar_height)

    # Place Plank across the pillars.
    with step(r, 'place_plank') as s:
        dest_plank = place_at(
            actual_bridge_center, 
            z=pillar_height, 
            orient=('axis', actual_axis_az),
            descent_speed=0.005 
        )
        
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
            
        # Put the plank down across the pillars. 
        # We use relax=True to avoid knocking the pillars over if it touches them.
        why = put(r, held, dest_plank, relax=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

