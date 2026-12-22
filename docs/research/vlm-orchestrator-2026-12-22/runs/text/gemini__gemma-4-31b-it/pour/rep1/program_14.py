from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify source (smaller radius) and target (larger radius) cups.
    2. Perform a robust pick of the source cup using a 'mid' grasp.
    3. Move the cup to a pouring position p_ref_xy calculated to place the
       lip of the source cup securely inside the target cup's rim.
    4. Tilt the cup carefully to pour the beads, using a height that ensures
       the lip clears the target rim without knocking the cup.
    5. Return the source cup to its original position upright.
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
    
    # Pouring Geometry Calculation:
    # Source cup height H ~ 65mm, radius R ~ 23mm.
    # Tilt angle theta = 85 deg.
    # Horizontal distance from center to lip: x_lip = H*sin(theta) + R*cos(theta)
    # x_lip approx 65*0.996 + 23*0.087 approx 64.7 + 2.0 = 66.7 mm.
    # We want the lip to be close to the target center (e.g., 0-10mm offset).
    # p_ref_dist is the distance between source and target centers.
    # D = x_lip - offset. Using D = 65mm puts the lip ~2mm from the center.
    # This is safe from collision: D - R_source*cos(theta) - R_target approx 65 - 2 - 36 = 27mm.
    p_ref_dist = 0.065 
    p_ref_xy = T_center_xy - p_ref_dist * dir_ST
    
    # Ensure p_ref_xy is within the reachable workspace (roughly 12-25 cm from base)
    dist_P = np.linalg.norm(p_ref_xy)
    if dist_P < 0.13:
        p_ref_xy = (p_ref_xy / dist_P) * 0.13
    elif dist_P > 0.24:
        p_ref_xy = (p_ref_xy / dist_P) * 0.24
    
    # Use a simple Place at the current position for pick_for to ensure success.
    pick_place = place_at(S_center_xy, z=0)
    
    with step(r, 'pick') as s:
        # 'mid' grasp is stable for pouring.
        held, why = pick_for(r, source_cup, pick_place, at='mid')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # Tilt angle: 85 degrees ensures beads flow out effectively.
        theta = math.radians(85)
        
        # 1. Lift and move to safe height above pouring location.
        # z=0.15m is well above both cups to avoid collisions.
        p_safe_xy = p_ref_xy
        p_safe_z = 0.15
        turn = az_ST
        p_tcp_safe, r_tcp_safe = held.tcp_for(np.array([p_safe_xy[0], p_safe_xy[1], p_safe_z]), turn)
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)
        
        # 2. Lower to pouring height (upright).
        # Target cup height is ~50mm. 
        # Lip height z_lip = z_pour + H*cos(theta) - R*sin(theta) approx z_pour - 17mm.
        # If z_pour = 0.10, z_lip = 83mm, which is ~33mm above target rim.
        pour_z = 0.10
        p_up = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
        p_tcp_up, r_tcp_up = held.tcp_for(p_up, turn)
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
        # 3. Tilt to pour beads.
        # Tilt axis V is perpendicular to the source-target direction in the XY plane.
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
        
        # 6. Lift back to safe height.
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)

    with step(r, 'place_back') as s:
        # Return source cup to its original position upright on the table.
        # We use place_at for precision.
        back_place = place_at(S_center_xy, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

