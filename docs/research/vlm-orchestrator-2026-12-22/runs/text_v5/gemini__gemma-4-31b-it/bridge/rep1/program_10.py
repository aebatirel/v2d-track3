from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Strategy:
    1. Identify the two pillars (tallest blocks) and the plank (shortest block).
    2. Move the plank to a safe, fixed area to prevent collisions and facilitate picking.
    3. Place the two pillars at a stable center-to-center distance (7.5 cm) 
       along the axis connecting their initial positions.
    4. Use 'mid' grasp and compliance (relax=True) to keep pillars upright.
    5. Place the plank across the two pillars.
    """

    def get_bridge_parts(scene):
        """Identify pillars as the tallest parts and the plank as the shortest."""
        if len(scene.parts) < 3:
            return None, None, None
        # Sort by height (top) descending
        sorted_parts = sorted(scene.parts, key=lambda p: p.top, reverse=True)
        p1 = sorted_parts[0]
        p2 = sorted_parts[1]
        # Plank is likely the shortest block among the candidates
        plank = sorted_parts[-1]
        return p1, p2, plank

    # 1. Initial Perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        p1, p2, plank = get_bridge_parts(sc)
        if p1 is None or p2 is None or plank is None:
            return s.fail('perception')
        
        # Calculate bridge geometry based on initial positions to keep it in the workspace.
        c1 = np.array(p1.center)
        c2 = np.array(p2.center)
        bridge_center = (c1 + c2) / 2.0
        
        axis_vec = c2 - c1
        axis_len = np.linalg.norm(axis_vec)
        if axis_len < 1e-3:
            return s.fail('perception')
        u = axis_vec / axis_len
        
        # Target distance: 7.5 cm center-to-center.
        # Pillars ~3cm -> Gap ~4.5cm (>= 4cm requirement).
        # Plank 12-14cm -> Overlap ~2.25-3.25cm on each side (stable).
        dist_half = 0.0375 
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        s.note(bridge_center=bridge_center, axis_az=math.atan2(u[1], u[0]))

    # 2. Move Plank out of the way.
    # Use a fixed safe position far from the bridge area.
    with step(r, 'clear_plank') as s:
        safe_place = place_at(np.array([0.12, 0.15]), z=0.0)
        
        held, why = pick_for(r, plank, safe_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, safe_place)
        if why:
            return s.fail(why)

    # 3. Move Pillars.
    pillars_to_move = [p1, p2]
    targets = [target_p1, target_p2]
    for i in range(2):
        with step(r, f'move_pillar_{i}') as s:
            sc_update = see(r)
            # Find pillar by ID or the closest matching tall part.
            pillar = sc_update.get(pillars_to_move[i])
            if pillar is None:
                # Fallback: find the nearest tall block to the original position.
                pillar = sc_update.find('block', near=pillars_to_move[i].center, within=0.05)
                if pillar is None:
                    # Final fallback: just take the tallest remaining block.
                    candidates = [p for p in sc_update.parts if p.top > 0.03]
                    pillar = candidates[0] if candidates else None
                    
                if pillar is None:
                    return s.fail('perception')
            
            # Use 'mid' grasp for better stability with tall narrow pillars.
            dest = place_at(targets[i], z=0.0, descent_speed=0.01)
            
            held, why = pick_for(r, pillar, dest, at='mid')
            if held is None:
                return s.fail(why)
            
            # relax=True avoids toppling the pillar if the robot hits the table slightly early.
            why = put(r, held, dest, relax=True, wait=0.2)
            if why:
                return s.fail(why)

    # 4. Final perception to refine the plank's placement.
    with step(r, 'final_perception') as s:
        sc_final = see(r)
        # Identify current positions of the two pillars.
        # We expect the two tallest parts to be our pillars now.
        current_pillars = sorted([p for p in sc_final.parts if p.top > 0.03], key=lambda p: p.top, reverse=True)
        if len(current_pillars) < 2:
            return s.fail('perception')
        
        p1_now, p2_now = current_pillars[0], current_pillars[1]
        plank_now = sc_final.find('block', near=np.array([0.12, 0.15]), within=0.05)
        if plank_now is None:
            # Search for the flattest block if the safe spot perception failed.
            plank_now = sorted(sc_final.parts, key=lambda p: p.top)[0]
            if plank_now is None:
                return s.fail('perception')
        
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
        why = put(r, held, dest_plank, relax=True, wait=0.2)
        if why:
            return s.fail(why)

    return None

