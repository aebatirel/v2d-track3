from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify source (smaller radius) and target (larger radius) cups.
    2. Define a pouring position (p_ref_xy, pour_z) such that when tilted, 
       the lip of the source cup is above the target cup.
    3. Use pick_for with a constraint Place (pour_place) to ensure a grasp
       that is reachable at the pouring location. 'mid' is generally more
       reachable than 'rim' for a wide variety of XY positions.
    4. Execute the pour: lift, move to pour location, tilt to pour beads, 
       hold, tilt back, and return.
    5. Put the source cup back upright on the table.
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

    # Geometry setup
    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    diff = T_center_xy - S_center_xy
    dist = np.linalg.norm(diff)
    dir_ST = diff / dist
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # Pouring Geometry:
    # Target cup radius ~3.5cm, Source radius ~2.3cm, Source height ~6.5cm.
    # To place the lip over the target center when tilted 80 deg:
    # Horizontal reach of lip is h * sin(80) approx 6.4 cm.
    p_ref_dist = 0.07  # Reference point (bottom center) 7cm from target center
    p_ref_xy = T_center_xy - p_ref_dist * dir_ST
    
    # We want the lip (top) to be above the target rim (~5cm).
    # Tilted lip height = pour_z + source_height * cos(80 deg).
    # 0.06 + 0.065 * 0.17 approx 0.071m.
    pour_z = 0.06
    
    # Use a Place at the pouring location as a constraint for pick_for.
    pour_place = place_at(p_ref_xy, z=pour_z)
    
    with step(r, 'pick') as s:
        # 'mid' is more robustly reachable across the workspace than 'rim'.
        held, why = pick_for(r, source_cup, pour_place, at='mid')
        if held is None:
            # Fallback to 'rim' if 'mid' is unreachable.
            held, why = pick_for(r, source_cup, pour_place, at='rim')
            if held is None:
                return s.fail(why)

    with step(r, 'pour') as s:
        # Target tilt angle (about 80 degrees)
        theta = math.radians(80)
        
        # Upright pose at the pouring location
        p_up = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
        turn = az_ST
        p_tcp_up, r_tcp_up = held.tcp_for(p_up, turn)
        
        # Tilt axis V is perpendicular to the source-target direction in the XY plane.
        # Rotating around V by theta tilts the cup towards the target cup.
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        R_tilt = rot(V, theta)
        
        # TCP pose for the tilted position (rotating around the reference point p_up)
        p_tcp_tilt = p_up + R_tilt @ (p_tcp_up - p_up)
        r_tcp_tilt = R_tilt @ r_tcp_up
        
        # Safe transition height for movement
        p_safe_xy = p_ref_xy
        p_safe_z = pour_z + 0.05
        p_tcp_safe, r_tcp_safe = held.tcp_for(np.array([p_safe_xy[0], p_safe_xy[1], p_safe_z]), turn)
        
        # 1. Lift from source position
        p_start_safe = np.array([S_center_xy[0], S_center_xy[1], 0.12])
        p_tcp_start, r_tcp_start = held.tcp_for(p_start_safe, turn)
        r.move_line(p_tcp_start, r_tcp_start, T=1.5)
        
        # 2. Move to safe height at pouring location
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)
        
        # 3. Lower to pouring height (upright)
        r.move_line(p_tcp_up, r_tcp_up, T=1.0)
        
        # 4. Tilt to pour beads
        r.move_line(p_tcp_tilt, r_tcp_tilt, T=2.0)
        
        # 5. Hold tilt to ensure beads flow
        r.hold(T=2.5)
        
        # 6. Tilt back to upright
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
        # 7. Lift back to safe height
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)

    with step(r, 'place_back') as s:
        # Return source cup to its original position upright on the table.
        back_place = place_at(S_center_xy, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

