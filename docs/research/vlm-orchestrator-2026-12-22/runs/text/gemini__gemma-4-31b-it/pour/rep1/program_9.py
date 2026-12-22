from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify source (smaller radius) and target (larger radius) cups.
    2. Use pick_for with a constraint place at the source cup's original position 
       to ensure the grasp is reachable. Using 'rim' grasp for better stability.
    3. Calculate a pouring position P_ref (bottom center of source cup) that is 
       far enough from the target cup to avoid knocking it, but close enough 
       that when tilted, the lip is positioned over the target cup's center.
    4. Execute a controlled trajectory: lift, move to P_ref, tilt, hold, tilt back, return.
    5. Return the source cup upright on the table.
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

    # Coordinate and geometry setup
    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    diff = T_center_xy - S_center_xy
    dist = np.linalg.norm(diff)
    dir_ST = diff / dist
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    with step(r, 'pick') as s:
        # To avoid 'unreachable' errors, we use the cup's current position as the constraint.
        # A 'rim' grasp (higher) typically gives the robot more wrist flexibility.
        constraint_place = place_at(S_center_xy, z=0)
        held, why = pick_for(r, source_cup, constraint_place, at='rim')
        if held is None:
            return s.fail(why)

    # Pouring Geometry Calculation
    # Source cup height H
    H = source_cup.top
    # Target tilt angle theta (about 80 degrees as per sk)
    theta = math.radians(80)
    
    # To prevent knocking the target cup (radius ~4cm) while the source cup (radius ~2.5cm) 
    # is upright, the reference point P_ref must be at least 6.5cm away.
    # When tilted 80 deg, the lip extends ~H*sin(80) = 6.4cm.
    # If P_ref is 7.5cm from T_center, the lip is 7.5 - 6.4 = 1.1cm from T_center.
    p_ref_dist = 0.075 
    p_ref_xy = T_center_xy - p_ref_dist * dir_ST
    
    # Pour height: we want the lip (H * cos(theta) above P_ref) to be 
    # slightly above the target cup's rim (target_cup.top).
    # target_cup.top is around 4-5cm.
    pour_z = (target_cup.top + 0.02) - (H * math.cos(theta))
    p_ref = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
    
    with step(r, 'pour') as s:
        # Orientation: source cup axis points toward target cup for the rotation
        turn = az_ST
        
        # TCP pose for the upright position at the pouring reference point
        p_tcp_up, r_tcp_up = held.tcp_for(p_ref, turn)
        
        # Tilt axis V is perpendicular to the source-target direction in the XY plane
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        R_tilt = rot(V, theta)
        
        # TCP pose for the tilted position (rotating around the reference point P_ref)
        # The tool's TCP is offset from P_ref.
        p_tcp_tilt = p_ref + R_tilt @ (p_tcp_up - p_ref)
        r_tcp_tilt = R_tilt @ r_tcp_up
        
        # Path planning
        p_safe_z = p_ref[2] + 0.06
        p_safe = np.array([p_ref[0], p_ref[1], p_safe_z])
        p_tcp_safe, r_tcp_safe = held.tcp_for(p_safe, turn)
        
        # 1. Lift from source position
        p_start_safe = S_center_xy + np.array([0, 0, 0.1])
        p_tcp_start, r_tcp_start = held.tcp_for(p_start_safe, turn)
        r.move_line(p_tcp_start, r_tcp_start, T=1.5)
        
        # 2. Move to safe height at pouring location
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)
        
        # 3. Lower to pouring height (still upright)
        r.move_line(p_tcp_up, r_tcp_up, T=1.0)
        
        # 4. Tilt to pour beads
        r.move_line(p_tcp_tilt, r_tcp_tilt, T=2.0)
        
        # 5. Hold tilt for sufficient flow
        r.hold(T=2.5)
        
        # 6. Tilt back to upright
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
        # 7. Lift back to safe height
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)

    with step(r, 'place_back') as s:
        # Put the source cup back on the table upright at its original position.
        # Using place_at for the final drop.
        back_place = place_at(S_center_xy, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

