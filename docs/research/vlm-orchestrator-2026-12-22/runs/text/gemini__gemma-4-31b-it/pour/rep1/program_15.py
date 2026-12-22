from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify source (smaller radius) and target (larger radius) cups.
    2. Perform a robust pick of the source cup using 'mid' grasp and tight closing.
    3. Move the cup to a pouring position p_ref_xy calculated to place the
       lip of the source cup directly above the target cup's center.
    4. Lower to a height where the lip is ~10-15mm above the target rim.
    5. Tilt the cup to 80 degrees to pour the beads effectively.
    6. Return the source cup to its original position upright, using a high
       hover height to avoid any collisions or reachability issues during movement.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Source cup is smaller (radius 21-25mm), target is larger (radius 33-40mm)
        source_cup = min(cups, key=lambda c: c.radius)
        target_cup = max(cups, key=lambda c: c.radius)
        
        s.note(source_radius=source_cup.radius, target_radius=target_cup.radius)

    # Convert centers to numpy arrays for vector math
    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    
    # Direction from source to target
    diff = T_center_xy - S_center_xy
    dist_ST = np.linalg.norm(diff)
    dir_ST = diff / dist_ST
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # Pouring Geometry:
    # Source cup height H ~ 65mm, radius R ~ 23mm.
    # Tilt angle theta = 80 deg.
    # x_lip = H*sin(theta) + R*cos(theta) approx 65*0.985 + 23*0.174 approx 64 + 4 = 68 mm.
    p_ref_dist = 0.068 
    p_ref_xy = T_center_xy - p_ref_dist * dir_ST
    
    # Ensure p_ref_xy is within the reachable workspace (roughly 12-25 cm from base)
    dist_P = np.linalg.norm(p_ref_xy)
    if dist_P < 0.13:
        p_ref_xy = (p_ref_xy / dist_P) * 0.13
    elif dist_P > 0.24:
        p_ref_xy = (p_ref_xy / dist_P) * 0.24
    
    # Use a simple Place for pick_for to ensure valid reachable grasp planning.
    pick_place = place_at(S_center_xy, z=0)
    
    with step(r, 'pick') as s:
        # 'mid' grasp is stable; close_s=0.3 ensures a tighter grip to prevent slipping during tilt.
        held, why = pick_for(r, source_cup, pick_place, at='mid', close_s=0.3)
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # Tilt angle: 80 degrees is usually enough to empty the lower third.
        theta = math.radians(80)
        
        # 1. Lift and move to safe height above pouring location.
        p_safe_xy = p_ref_xy
        p_safe_z = 0.15
        turn = az_ST
        p_tcp_safe, r_tcp_safe = held.tcp_for(np.array([p_safe_xy[0], p_safe_xy[1], p_safe_z]), turn)
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)
        
        # 2. Lower to pouring height (upright).
        # Target cup height ~50mm. 
        # Lip height z_lip = z_pour + H*cos(theta) - R*sin(theta) 
        # approx z_pour + 65*0.174 - 23*0.985 approx z_pour + 11.3 - 22.6 = z_pour - 11.3mm.
        # For z_pour = 0.08m, z_lip = 80 - 11.3 = 68.7mm, which is ~15mm above the rim.
        pour_z = 0.08
        p_up = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
        p_tcp_up, r_tcp_up = held.tcp_for(p_up, turn)
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
        # 3. Tilt to pour beads.
        # Tilt axis V is perpendicular to the source-target direction.
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        R_tilt = rot(V, theta)
        
        # Rotate the TCP position and orientation around the reference point p_up.
        p_tcp_tilt = p_up + R_tilt @ (p_tcp_up - p_up)
        r_tcp_tilt = R_tilt @ r_tcp_up
        r.move_line(p_tcp_tilt, r_tcp_tilt, T=2.0)
        
        # 4. Hold tilt to ensure beads flow completely.
        r.hold(T=2.0)
        
        # 5. Tilt back to upright.
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
        # 6. Lift back to safe height to avoid knocking the target cup.
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)

    with step(r, 'place_back') as s:
        # Return source cup to its original position.
        # Using a high hover (0.15) ensures a clear path and avoids IK warnings/drops.
        back_place = place_at(S_center_xy, z=0, hover=0.15)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

