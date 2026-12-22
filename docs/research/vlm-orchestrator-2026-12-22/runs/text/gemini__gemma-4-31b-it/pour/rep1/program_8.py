from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Strategy:
    1. Identify source (smaller radius) and target (larger radius) cups.
    2. Use a 'mid' grasp for the source cup and a 'Place' at a mid-point between the 
       cups to ensure reachability during the pick_for process.
    3. Calculate the pouring reference point P_ref (bottom center of source cup) 
       such that when tilted, the lip is positioned slightly inside the target 
       cup's rim to maximize reachability from the base.
    4. Perform a controlled tilt-pour-tilt back sequence.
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

    # Coordinate and geometry setup
    S_center_xy = np.array(source_cup.center)
    T_center_xy = np.array(target_cup.center)
    diff = T_center_xy - S_center_xy
    dist = np.linalg.norm(diff)
    dir_ST = diff / dist
    az_ST = math.atan2(dir_ST[1], dir_ST[0])
    
    # We use a mid-point for the pick_for Place to avoid 'unreachable' errors.
    # The actual movements are handled via lower-level API (move_line) to ensure 
    # we can execute the specific pouring trajectory.
    mid_xy = (S_center_xy + T_center_xy) / 2
    
    with step(r, 'pick') as s:
        # Grasp at 'mid' height for better reachability and stability
        constraint_place = place_at(mid_xy, z=0.05)
        held, why = pick_for(r, source_cup, constraint_place, at='mid')
        if held is None:
            return s.fail(why)

    # Pouring Geometry:
    # Source height H is approx 65mm.
    # Tilt angle theta = 80 degrees.
    H = source_cup.top
    theta = math.radians(80)
    
    # Lip horizontal offset: H * sin(theta) approx 64mm.
    # We shift the reference point 2cm closer to the target center than 
    # the full offset to move the robot's wrist further from the base axis.
    lip_offset = H * math.sin(theta) - 0.02
    p_ref_xy = T_center_xy - lip_offset * dir_ST
    
    # Target rim height is approx 45mm.
    # Lip height when tilted: z_ref + H * cos(theta).
    # We want Lip height to be approx target_cup.top + 10mm.
    pour_z = (target_cup.top + 0.01) - (H * math.cos(theta))
    p_ref = np.array([p_ref_xy[0], p_ref_xy[1], pour_z])
    
    with step(r, 'pour') as s:
        # Orientation: Cup axis points toward target cup
        turn = az_ST
        
        # TCP pose for the upright position at the pouring reference point
        p_tcp_up, r_tcp_up = held.tcp_for(p_ref, turn)
        
        # Tilt axis V is perpendicular to the source-target direction
        V = np.array([-math.sin(az_ST), math.cos(az_ST), 0])
        R_tilt = rot(V, theta)
        
        # TCP pose for the tilted position (rotating around the reference point P_ref)
        p_tcp_tilt = p_ref + R_tilt @ (p_tcp_up - p_ref)
        r_tcp_tilt = R_tilt @ r_tcp_up
        
        # Safe travel height
        p_safe = p_ref + np.array([0, 0, 0.06])
        p_tcp_safe, r_tcp_safe = held.tcp_for(p_safe, turn)
        
        # Motion Sequence
        # 1. Lift to safe height above the start
        p_start_safe, r_start_safe = held.tcp_for(S_center_xy + np.array([0, 0, 0.1]), az_ST)
        r.move_line(p_start_safe, r_start_safe, T=1.5)
        
        # 2. Move to safe height at pouring location
        r.move_line(p_tcp_safe, r_tcp_safe, T=1.5)
        
        # 3. Lower to pouring height (upright)
        r.move_line(p_tcp_up, r_tcp_up, T=1.5)
        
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
        back_place = place_at(S_center_xy, z=0)
        why = put(r, held, back_place)
        if why:
            return s.fail(why)

    return None

