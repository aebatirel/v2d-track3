from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify the source cup (smaller radius) and target cup (larger radius).
    2. Define a pouring position P_ref (the source cup's bottom center) such that
       when tilted by ~80 degrees, the lip of the source cup is positioned
       above the target cup's opening.
    3. Use pick_for with at='rim' to find a grasp that is reachable at P_ref.
    4. Execute the pour: move to P_ref, tilt to pour, hold, then tilt back.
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
    # Target: Bottom center T_center_xy, Height ~45mm
    # Source: Bottom center P_ref, Height H ~65mm
    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    diff = T_center_xy - S_center_xy
    dist = np.linalg.norm(diff)
    dir_ST = diff / dist
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # Pouring parameters:
    # Source height H ~ 0.065 m. Tilt theta ~ 80 deg.
    # Lip offset from bottom center: H*sin(theta) approx 0.064 m.
    # Target rim height ~ 0.045 m. 
    # Lip height when tilted: z_ref + H*cos(theta).
    # We want z_ref + H*cos(theta) > target_rim_height.
    # 0.056 + 0.065*cos(80deg) approx 0.056 + 0.011 = 0.067 m (Safe).
    pour_offset_dist = 0.063 
    pour_z = 0.056 
    
    p_ref_xy = T_center_xy - pour_offset_dist * dir_ST
    p_ref = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
    
    with step(r, 'pick') as s:
        # Use place_at for the reachability check.
        # 'at=rim' is generally more reachable for cups in this arm's workspace.
        pour_place = place_at(p_ref_xy, z=pour_z)
        held, why = pick_for(r, source_cup, pour_place, at='rim')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # Orient the cup towards the target cup
        turn = az_ST
        
        # TCP pose for the upright position at the pouring reference point
        p_tcp_up, r_tcp_up = held.tcp_for(p_ref, turn)
        
        # Tilt axis V is perpendicular to the source-target direction
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        theta = math.radians(80)
        R_tilt = rot(V, theta)
        
        # TCP pose for the tilted position (rotating around P_ref)
        p_tcp_tilt = p_ref + R_tilt @ (p_tcp_up - p_ref)
        r_tcp_tilt = R_tilt @ r_tcp_up
        
        # 1. Move to a safe approach height above P_ref
        p_safe = p_ref + np.array([0, 0, 0.05])
        p_tcp_safe, r_tcp_safe = held.tcp_for(p_safe, turn)
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)
        
        # 2. Lower to the upright pouring position
        r.move_line(p_tcp_up, r_tcp_up, T=2.0)
        
        # 3. Tilt to pour the beads
        r.move_line(p_tcp_tilt, r_tcp_tilt, T=2.0)
        
        # 4. Hold the tilt to ensure all beads flow (approx 2s)
        r.hold(T=2.0)
        
        # 5. Tilt back to upright
        r.move_line(p_tcp_up, r_tcp_up, T=2.0)
        
        # 6. Lift back to safe height
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)

    with step(r, 'place_back') as s:
        # Put the source cup back on the table upright at its original position.
        back_place = place_at(S_center_xy, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

