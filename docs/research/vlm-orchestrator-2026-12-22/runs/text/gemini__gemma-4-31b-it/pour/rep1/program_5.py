from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify the source cup (smaller radius) and target cup (larger radius).
    2. Calculate a pouring reference position P_ref where the source cup's bottom center
       will be located such that when tilted, the lip is above the target cup's center.
    3. Get a grasp using pick_for based on this pouring position (upright).
    4. Move to P_ref, tilt the cup to pour the beads, hold, and tilt back.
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

    # Geometry for pouring
    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    diff = T_center_xy - S_center_xy
    dist = np.linalg.norm(diff)
    dir_ST = diff / dist
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # Pouring parameters
    # Target: Cup height ~65mm. Tilt ~80 deg.
    # Horizontal offset to put lip over target center: H * sin(80deg) approx 64mm.
    pour_offset_dist = 0.062 
    # Height of reference point (bottom center) to keep lip (~11mm above ref_z when tilted)
    # above target rim (~50mm).
    pour_z = 0.065 
    
    p_ref_xy = T_center_xy - pour_offset_dist * dir_ST
    p_ref = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
    
    # Use a Place at the pouring position to find a reachable grasp for the upright pose.
    # This ensures the grasp we pick is compatible with the pose we need for pouring.
    with step(r, 'pick') as s:
        # Use a simple place_at for the reachability check in pick_for.
        pour_place = place_at(p_ref_xy, z=pour_z)
        
        # 'at=mid' is generally more stable for this size of cup.
        held, why = pick_for(r, source_cup, pour_place, at='mid')
        if held is None:
            return s.fail(why)

    with step(r, 'pour') as s:
        # To pour towards the target, we rotate about an axis perpendicular to dir_ST.
        # We want the cup's alignment (turn) to be az_ST.
        turn = az_ST
        
        # Get TCP pose for the upright position at P_ref.
        # held.tcp_for returns (position, rotation_matrix).
        p_tcp_up, r_tcp_up = held.tcp_for(p_ref, turn)
        
        # Define tilt rotation: rotate around axis V (perpendicular to dir_ST)
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        theta = math.radians(80)
        R_tilt = rot(V, theta)
        
        # Calculate TCP pose for the tilted position.
        # The cup rotates around its reference point p_ref.
        p_tcp_tilt = p_ref + R_tilt @ (p_tcp_up - p_ref)
        r_tcp_tilt = R_tilt @ r_tcp_up
        
        # 1. Approach: Move to a safe height above the pouring position
        p_safe = p_ref + np.array([0, 0, 0.05])
        p_tcp_safe, r_tcp_safe = held.tcp_for(p_safe, turn)
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)
        
        # 2. Lower to pouring height (upright)
        r.move_line(p_tcp_up, r_tcp_up, T=2.0)
        
        # 3. Tilt to pour
        r.move_line(p_tcp_tilt, r_tcp_tilt, T=2.0)
        
        # 4. Hold tilt to ensure beads flow (approx 1.5s based on video phases)
        r.hold(T=1.5)
        
        # 5. Tilt back to upright
        r.move_line(p_tcp_up, r_tcp_up, T=2.0)
        
        # 6. Lift away
        r.move_line(p_tcp_safe, r_tcp_safe, T=2.0)

    with step(r, 'place_back') as s:
        # Put the source cup back on the table upright at its original position.
        back_place = place_at(S_center_xy, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

