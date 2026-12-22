from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Use see(r) to identify the source cup (smaller radius) and target cup (larger).
    2. Calculate the direction vector dir_ST from source to target.
    3. Plan a pouring pose: 
       - When the source cup is tilted at theta = 80 deg, its lip is roughly 6.8cm 
         horizontally from its bottom center and 1cm below it.
       - To pour into the target cup (T_center), the source cup's bottom center 
         should be at T_center - 0.068 * dir_ST.
    4. Use pick_for with a Place at this pouring location to ensure the grasp is reachable.
    5. Move the cup to the pouring position, rotate it to align the pour direction 
       with dir_ST, and tilt it.
    6. Return the cup to the table upright.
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
    
    # Pouring parameters
    theta = math.radians(80)
    # At 80 deg tilt, lip is ~6.8cm from center and ~1.1cm below it.
    # Target rim is ~4.5cm. So source bottom center should be ~5.6cm above table.
    pour_offset_dist = 0.068
    pour_z = 0.065 
    
    # Define the target point for the bottom center during the pour
    p_pour_xy = T_center - pour_offset_dist * dir_ST
    p_pour_xyz = np.array([p_pour_xy[0], p_pour_xy[1], pour_z])
    
    # Use place_at to define the destination for pick_for reachability check.
    # pick_for will ensure the chosen grasp is reachable at this position.
    pour_place = place_at(p_pour_xyz, z=pour_z)
    
    with step(r, 'pick') as s:
        # 'at=rim' is better for pouring as it keeps the gripper away from the table/target.
        held, why = pick_for(r, source_cup, pour_place, at='rim')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # To pour in direction dir_ST, the cup's local x-axis (pour axis) 
        # must align with dir_ST. 
        # The actual rotation of the cup is R_cup = topdown_R(turn) @ topdown_R(held.plan.az).
        # Pour direction is R_cup @ [1, 0, 0]^T = topdown_R(turn + held.plan.az) @ [1, 0, 0]^T.
        # We need turn + held.plan.az = az_ST.
        turn = az_ST - held.plan.az
        
        # TCP position and orientation for the upright pose at the pour location
        tcp_upright = held.tcp_for(p_pour_xyz, turn)
        R_upright = topdown_R(turn) @ topdown_R(held.plan.az)
        
        # 1. Move to upright pose above the target cup to avoid collisions
        p_safe_xyz = p_pour_xyz + np.array([0, 0, 0.08])
        tcp_safe = held.tcp_for(p_safe_xyz, turn)
        r.move_line(tcp_safe, R_upright, T=2.0)
        
        # 2. Lower to pour height
        r.move_line(tcp_upright, R_upright, T=2.0)
        
        # 3. Tilt to pour. The axis of rotation V is the cup's local y-axis.
        # V = R_upright @ [0, 1, 0]^T = topdown_R(az_ST) @ [0, 1, 0]^T.
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        R_tilt = rot(V, theta) @ R_upright
        r.move_line(tcp_upright, R_tilt, T=2.0)
        
        # 4. Wait for beads to pour
        r.hold(T=2.0)
        
        # 5. Tilt back to upright
        r.move_line(tcp_upright, R_upright, T=2.0)
        
        # 6. Lift away
        r.move_line(tcp_safe, R_upright, T=2.0)

    with step(r, 'place_back') as s:
        # Put the source cup back on the table upright near its original spot
        back_place = place_at(S_center, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None
