from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify source (smaller radius) and target (larger radius) cups.
    2. Perform a simple pick of the source cup. To avoid 'unreachable' errors during 
       pick_for, we constrain it only to the pick position.
    3. Move the cup to a calculated pouring position P.
    4. Tilt the cup to pour the beads into the target cup.
    5. Return the source cup to its original position.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Source cup is smaller, target is larger
        source_cup = min(cups, key=lambda c: c.radius)
        target_cup = max(cups, key=lambda c: c.radius)
        
        s.note(source_radius=source_cup.radius, target_radius=target_cup.radius)

    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    diff = T_center_xy - S_center_xy
    dist_ST = np.linalg.norm(diff)
    dir_ST = diff / dist_ST
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # Pouring Geometry:
    # We want the lip of the source cup to be inside the target cup's rim.
    # Source height ~6.5cm. Tilted 80 deg, the lip is ~6.3cm horizontally from the base center.
    # Target radius is ~3.5-4.0cm. 
    # Setting the source center at 10cm from target center places the lip 
    # approx 3.7cm from target center, which is inside the rim.
    p_ref_dist = 0.10 
    p_ref_xy = T_center_xy - p_ref_dist * dir_ST
    
    # Ensure p_ref_xy is within the reachable workspace (roughly 12-25 cm from base)
    dist_P = np.linalg.norm(p_ref_xy)
    if dist_P < 0.13:
        p_ref_xy = (p_ref_xy / dist_P) * 0.13
    
    # Use a simple Place at the current position for pick_for to ensure success.
    # The generic 'mid' grasp is flexible for subsequent movement.
    pick_place = place_at(S_center_xy, z=0)
    
    with step(r, 'pick') as s:
        held, why = pick_for(r, source_cup, pick_place, at='mid')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # Target tilt angle (about 80 degrees)
        theta = math.radians(80)
        
        # 1. Lift and move to safe height above pouring location
        # Safe height z=0.15m is well above the cups.
        p_safe_xy = p_ref_xy
        p_safe_z = 0.15
        turn = az_ST
        p_tcp_safe, r_tcp_safe = held.tcp_for(np.array([p_safe_xy[0], p_safe_xy[1], p_safe_z]), turn)
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)
        
        # 2. Lower to pouring height (upright)
        # Reference point (bottom center) at 5cm height.
        pour_z = 0.05
        p_up = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
        p_tcp_up, r_tcp_up = held.tcp_for(p_up, turn)
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
        # 3. Tilt to pour beads
        # Tilt axis V is perpendicular to the source-target direction in the XY plane.
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        R_tilt = rot(V, theta)
        
        # Calculate TCP pose for the tilted position by rotating around the reference point p_up.
        p_tcp_tilt = p_up + R_tilt @ (p_tcp_up - p_up)
        r_tcp_tilt = R_tilt @ r_tcp_up
        r.move_line(p_tcp_tilt, r_tcp_tilt, T=2.0)
        
        # 4. Hold tilt to ensure beads flow
        r.hold(T=2.0)
        
        # 5. Tilt back to upright
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
        # 6. Lift back to safe height
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)

    with step(r, 'place_back') as s:
        # Return source cup to its original position upright on the table.
        back_place = place_at(S_center_xy, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

