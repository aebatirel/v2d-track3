from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify the source cup (smaller radius) and target cup (larger radius).
    2. Calculate a pouring position that is:
       - Roughly 6.5cm away from the target cup's center.
       - Aligned with the vector from source to target.
       - Shifted to be at least 15cm from the robot base to avoid reachability (singularity) issues.
       - High enough (z=0.07m) so that when tilted, the lip is above the target cup's rim.
    3. Use pick_for with this pour_place to find a grasp that is reachable at the destination.
    4. Execute the pour:
       - Move to a safe height above the pour position.
       - Lower to the pour height.
       - Tilt the cup to pour the beads.
       - Tilt back and lift.
    5. Return the source cup upright to the table.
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
    # At 80 deg tilt, the lip is ~6.8cm horizontally from the bottom center
    # and ~1.1cm below the bottom center's height.
    # Target rim height is ~4.5cm.
    # So bottom center should be at ~4.5 + 1.1 + 1.0 (gap) = 6.6cm.
    pour_offset_dist = 0.065
    pour_z = 0.07 
    
    # Calculate target XY for the bottom center during the pour
    p_pour_xy = T_center - pour_offset_dist * dir_ST
    
    # Ensure the pour position is within the robot's "sweet spot" (avoiding the inner limit)
    dist_from_base = np.linalg.norm(p_pour_xy)
    if dist_from_base < 0.15:
        # Shift slightly away from the base to improve reachability
        p_pour_xy = (p_pour_xy / dist_from_base) * 0.15
    
    p_pour_xyz = np.array([p_pour_xy[0], p_pour_xy[1], pour_z])
    
    # Define the Place for the pick_for reachability check.
    # We use a high z to ensure we don't hit the target cup during the approach.
    pour_place = place_at(p_pour_xyz, z=pour_z)
    
    with step(r, 'pick') as s:
        # 'at=rim' is typically safer for pouring as the gripper is high up.
        held, why = pick_for(r, source_cup, pour_place, at='rim')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # Align the cup's local X-axis (the pour axis) with the direction to the target.
        # The held part's orientation is determined by the grasp (held.plan.az).
        # We want (turn + held.plan.az) = az_ST.
        turn = az_ST - held.plan.az
        
        # TCP position and orientation for the upright pose at the pour location.
        tcp_upright = held.tcp_for(p_pour_xyz, turn)
        R_upright = topdown_R(turn) @ topdown_R(held.plan.az)
        
        # 1. Move to a safe height above the target to avoid collisions.
        p_safe_xyz = p_pour_xyz + np.array([0, 0, 0.08])
        tcp_safe = held.tcp_for(p_safe_xyz, turn)
        r.move_line(tcp_safe, R_upright, T=2.0)
        
        # 2. Lower to the pouring height.
        r.move_line(tcp_upright, R_upright, T=2.0)
        
        # 3. Tilt to pour. The axis of rotation is the cup's local Y-axis.
        # V = R_upright @ [0, 1, 0]^T.
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        theta = math.radians(80)
        R_tilt = rot(V, theta) @ R_upright
        r.move_line(tcp_upright, R_tilt, T=2.0)
        
        # 4. Hold the tilt to ensure beads flow.
        r.hold(T=2.0)
        
        # 5. Tilt back to upright.
        r.move_line(tcp_upright, R_upright, T=2.0)
        
        # 6. Lift away from the target area.
        r.move_line(tcp_safe, R_upright, T=2.0)

    with step(r, 'place_back') as s:
        # Put the source cup back on the table upright at its original position.
        back_place = place_at(S_center, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

