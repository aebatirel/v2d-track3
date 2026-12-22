from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify the source cup (smaller radius) and target cup (larger radius).
    2. Get a valid grasp using pick_for with a safe reference place (place_aside).
    3. Move the source cup to a pouring position above the target cup.
    4. Tilt the cup to pour the beads, hold, and tilt back.
    5. Return the source cup upright to its original position.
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
    # Base center should be such that at 80deg tilt, the lip is above the target axis.
    # Lip horizontal distance approx H * sin(80) ~ 65mm * 0.98 ~ 64mm.
    pour_offset_dist = 0.060 
    pour_z = 0.08  # High enough to clear target rim (~5cm)
    p_pour_xy = T_center - pour_offset_dist * dir_ST
    p_pour_xyz = np.array([p_pour_xy[0], p_pour_xy[1], pour_z])
    
    # To avoid 'unreachable' during pick_for, we use a simpler place to find the grasp.
    # Most grasps that work for placing a cup aside will also work for this pour.
    with step(r, 'pick') as s:
        safe_place = place_aside(r, source_cup, 0.1)
        if safe_place is None:
            # Fallback to a generic reachable location
            safe_place = place_at([0.2, 0.0], z=0.0)
        
        # 'at=mid' is usually more robust for general reachability than 'rim'.
        held, why = pick_for(r, source_cup, safe_place, at='mid')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # We want the cup's tilt axis to be the gripper's X-axis.
        # The gripper's X-axis (direction it points) will be az_ST.
        turn = az_ST - held.plan.az
        
        # Base orientation (upright)
        R_upright = topdown_R(turn) @ topdown_R(held.plan.az)
        tcp_upright = held.tcp_for(p_pour_xyz, turn)
        
        # 1. Approach: Move to a safe height above the target
        p_safe_xyz = p_pour_xyz + np.array([0, 0, 0.05])
        tcp_safe = held.tcp_for(p_safe_xyz, turn)
        r.move_line(tcp_safe, R_upright, T=2.0)
        
        # 2. Lower to pouring height
        r.move_line(tcp_upright, R_upright, T=2.0)
        
        # 3. Tilt to pour. Rotate around the axis perpendicular to az_ST.
        # V is the axis of rotation (tangent to the circle at az_ST).
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        theta = math.radians(80)
        R_tilt = rot(V, theta) @ R_upright
        r.move_line(tcp_upright, R_tilt, T=2.0)
        
        # 4. Hold tilt to ensure beads flow
        r.hold(T=1.5)
        
        # 5. Tilt back to upright
        r.move_line(tcp_upright, R_upright, T=2.0)
        
        # 6. Lift away
        r.move_line(tcp_safe, R_upright, T=2.0)

    with step(r, 'place_back') as s:
        # Put the source cup back on the table upright at its original position.
        # We use a simple place_at to ensure it is placed exactly where it started.
        back_place = place_at(S_center, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

