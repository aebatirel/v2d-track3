from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify the source cup (smaller radius) and target cup (larger radius).
    2. Calculate a pouring reference point P_ref (bottom center of the source cup) 
       such that when tilted by ~80 degrees, the lip of the source cup is positioned 
       over the target cup's opening.
    3. Use pick_for with a conservative Place (lower z) to ensure reachability, 
       grasping the source cup at the rim.
    4. Execute a precise pour motion: lift, move to P_ref, tilt to ~80 deg, 
       hold, tilt back, and return.
    5. Put the source cup back on the table upright.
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
    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    diff = T_center_xy - S_center_xy
    dist = np.linalg.norm(diff)
    dir_ST = diff / dist
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # Pouring Parameters
    # Source height H ~ 65mm. Tilt theta ~ 80 deg.
    # The lip offset from bottom center is H * sin(theta) approx 63mm.
    # To place the lip over the target center, we place the bottom center 63mm away.
    pour_offset_dist = 0.063 
    # z_ref is the height of the bottom center.
    # Lip height when tilted: z_ref + H*cos(theta) approx z_ref + 0.011.
    # Target rim is ~45mm. z_ref = 0.04 makes lip height ~51mm (safe).
    pour_z = 0.04 
    p_ref_xy = T_center_xy - pour_offset_dist * dir_ST
    p_ref = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
    
    with step(r, 'pick') as s:
        # We use a lower z (0.02) in the Place object for the reachability check 
        # in pick_for, as this is more likely to be reachable across the workspace.
        # The actual pouring motion will be performed at pour_z.
        constraint_place = place_at(p_ref_xy, z=0.02)
        held, why = pick_for(r, source_cup, constraint_place, at='rim')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # The source cup should be oriented toward the target cup
        turn = az_ST
        
        # TCP pose for the upright position at the pouring reference point
        p_tcp_up, r_tcp_up = held.tcp_for(p_ref, turn)
        
        # Tilt axis V is perpendicular to the source-target direction (on xy plane)
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        theta = math.radians(80)
        R_tilt = rot(V, theta)
        
        # TCP pose for the tilted position (rotating around P_ref)
        p_tcp_tilt = p_ref + R_tilt @ (p_tcp_up - p_ref)
        r_tcp_tilt = R_tilt @ r_tcp_up
        
        # Safe height for travel
        p_safe = p_ref + np.array([0, 0, 0.05])
        p_tcp_safe, r_tcp_safe = held.tcp_for(p_safe, turn)
        
        # Sequence of motion
        # 1. Move to safe height
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)
        # 2. Lower to pouring height (upright)
        r.move_line(p_tcp_up, r_tcp_up, T=2.0)
        # 3. Tilt to pour beads
        r.move_line(p_tcp_tilt, r_tcp_tilt, T=2.0)
        # 4. Hold the tilt for a few seconds to ensure beads flow
        r.hold(T=2.5)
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

