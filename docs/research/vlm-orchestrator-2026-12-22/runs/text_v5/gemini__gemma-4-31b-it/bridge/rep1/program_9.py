from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Strategy:
    1. Identify the two pillars (tall blocks) and the plank (flat block).
    2. Move the plank to a safe area to prevent collisions while placing pillars.
    3. Place the two pillars at a stable center-to-center distance (7.5 cm)
       along the axis connecting their initial positions.
    4. Use compliance (relax=True) and a moderate descent speed to keep the 
       light pillars upright.
    5. Finalize the bridge by placing the plank across the two pillars.
    """

    def identify_parts(scene):
        """Identify pillars and plank. Pillars are the taller blocks."""
        all_parts = scene.parts
        if len(all_parts) < 3:
            return None, None, None
        
        # Pillars are blocks taller than 3 cm.
        pillars = [p for p in all_parts if p.kind == 'block' and p.top > 0.03]
        
        if len(pillars) >= 2:
            # Take the two tallest blocks as pillars.
            sorted_pillars = sorted(pillars, key=lambda p: p.top, reverse=True)
            p1, p2 = sorted_pillars[0], sorted_pillars[1]
            # The plank is the one that is not these two pillars.
            others = [p for p in all_parts if p.id not in (p1.id, p2.id)]
            plank = others[0] if others else None
            return p1, p2, plank
        else:
            # Fallback: Sort all parts by height.
            sorted_parts = sorted(all_parts, key=lambda p: p.top, reverse=True)
            return sorted_parts[0], sorted_parts[1], sorted_parts[2]

    # 1. Initial Perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        p1, p2, plank = identify_parts(sc)
        if p1 is None or p2 is None or plank is None:
            return s.fail('perception')
        
        # Calculate bridge geometry based on initial positions.
        c1 = np.array(p1.center)
        c2 = np.array(p2.center)
        bridge_center = (c1 + c2) / 2.0
        
        axis_vec = c2 - c1
        axis_len = np.linalg.norm(axis_vec)
        if axis_len < 1e-3:
            return s.fail('perception')
        u = axis_vec / axis_len
        
        # Target distance: 7.5 cm center-to-center.
        # Pillars ~3cm -> Gap ~4.5cm (>= 4cm req).
        # Plank 12-14cm -> Overlap ~2.25-3.25cm (stable).
        dist_half = 0.0375 
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        s.note(bridge_center=bridge_center, axis_az=math.atan2(u[1], u[0]))

    # 2. Move Plank out of the way.
    # Move it further (15cm) to avoid the robot sweeping it while moving pillars.
    with step(r, 'clear_plank') as s:
        safe_place = place_aside(r, plank, dist=0.15, scene=sc, clear_r=0.05)
        if safe_place is None:
            safe_place = place_at(np.array([0.15, 0.12]), z=0.0)
        
        held, why = pick_for(r, plank, safe_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, safe_place)
        if why:
            return s.fail(why)

    # 3. Move Pillars.
    pillars = [p1, p2]
    targets = [target_p1, target_p2]
    for i in range(2):
        with step(r, f'move_pillar_{i}') as s:
            sc_update = see(r)
            # Identify pillar by ID or proximity.
            pillar = sc_update.get(pillars[i])
            if pillar is None:
                pillar = sc_update.find('block', near=pillars[i].center, within=0.05)
                if pillar is None:
                    return s.fail('perception')
            
            # Use 'top' grasp to keep the block more vertical during placement.
            # Use a moderate descent speed (0.01 m/s) to avoid toppling while saving time.
            dest = place_at(targets[i], z=0.0, descent_speed=0.01)
            
            held, why = pick_for(r, pillar, dest, at='top')
            if held is None:
                return s.fail(why)
            
            # relax=True stops the robot from pushing the light pillar if it seats early.
            why = put(r, held, dest, relax=True, wait=0.3)
            if why:
                return s.fail(why)

    # 4. Final perception to refine the plank's placement.
    with step(r, 'final_perception') as s:
        sc_final = see(r)
        # Find the pillars and the plank again.
        p1_now, p2_now, plank_now = identify_parts(sc_final)
        if p1_now is None or p2_now is None or plank_now is None:
            return s.fail('perception')
        
        # Calculate the exact current axis and height.
        c1_now = np.array(p1_now.center)
        c2_now = np.array(p2_now.center)
        actual_bridge_center = (c1_now + c2_now) / 2.0
        u_now = (c2_now - c1_now) / np.linalg.norm(c2_now - c1_now)
        actual_axis_az = math.atan2(u_now[1], u_now[0])
        
        # Height is the average top of the pillars.
        pillar_height = (p1_now.top + p2_now.top) / 2.0
        
        s.note(bridge_center=actual_bridge_center, axis_az=actual_axis_az, pillar_height=pillar_height)

    # 5. Place Plank across the pillars.
    with step(r, 'place_plank') as s:
        dest_plank = place_at(
            actual_bridge_center, 
            z=pillar_height, 
            orient=('axis', actual_axis_az),
            descent_speed=0.01 
        )
        
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
            
        # relax=True prevents the plank from knocking pillars over upon contact.
        why = put(r, held, dest_plank, relax=True, wait=0.3)
        if why:
            return s.fail(why)

    return None

