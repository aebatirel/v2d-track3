from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    The strategy:
    1. Identify the source cup (smaller) and target cup (larger).
    2. Plan a grasp for the source cup that is reachable at a 'pouring' pose.
    3. Move the source cup to a position slightly offset from the target cup.
    4. Tilt the cup around an axis perpendicular to the source-target direction to pour beads.
    5. Return the source cup to its original position upright.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Source cup is smaller (radius 21-25mm), Target is larger (33-40mm)
        source_cup = min(cups, key=lambda c: c.radius)
        target_cup = max(cups, key=lambda c: c.radius)
        
        s.note(source_radius=source_cup.radius, target_radius=target_cup.radius)

    # Geometry for pouring
    S_center = np.array(source_cup.center)
    T_center = np.array(target_cup.center)
    dir_ST = (T_center - S_center) / np.linalg.norm(T_center - S_center)
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # Tilt axis V is perpendicular to the source-target direction
    # This ensures that tilting around V moves the cup towards the target
    V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
    
    # Pouring parameters
    theta = math.radians(80)  # Tilt angle for pouring granular material
    pour_z = 0.12             # Height of the reference point during pour
    
    # Position the cup slightly offset from target to allow for tilt swing
    # We place the reference point (bottom center) at T_center + offset
    # such that the lip is roughly over the target cup center when tilted.
    p_upright = T_center + 0.03 * dir_ST
    p_upright_xyz = np.array([p_upright[0], p_upright[1], pour_z])
    
    # Define a Place for pick_for to ensure the grasp is reachable at the pour pose
    pour_place = place_at(p_upright_xyz, z=pour_z)
    
    with step(r, 'pick') as s:
        # Pick the source cup. 'at=rim' is generally better for tilting
        held, why = pick_for(r, source_cup, pour_place, at='rim')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # 1. Move to upright pose above the target cup
        turn = held.plan.info['turn']
        R_upright = topdown_R(turn)
        tcp_upright = held.tcp_for(p_upright_xyz, turn)
        
        r.move_line(tcp_upright, R_upright, T=2.0)
        
        # 2. Tilt to pour
        # Tilt is a rotation around V in the world frame
        R_tilt = rot(V, theta) @ R_upright
        r.move_line(tcp_upright, R_tilt, T=2.0)
        
        # 3. Wait for beads to pour
        r.hold(T=1.5)
        
        # 4. Tilt back to upright
        r.move_line(tcp_upright, R_upright, T=2.0)

    with step(r, 'place_back') as s:
        # Put the source cup back on the table upright near its original spot
        # We use the original center found by see()
        back_place = place_at(S_center, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

