from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large) and return Cup 1 to its 
    original position, matching the demonstration video.
    """
    
    # Step 1: Perception - Identify the two cups
    with step(r, 'perception') as s:
        # Ensure the arm is folded away for a clear view
        r.home()
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Cup 1 is smaller (radius 21-25mm), Cup 2 is larger (radius 33-40mm)
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup1 = sorted_cups[0]  # Source (small)
        cup2 = sorted_cups[1]  # Destination (large)
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the return place for Cup 1 at its original location.
    # Using z=0.0 to be as flush as possible to the table.
    dest_cup1 = place_at(cup1.center, z=0.0, gap=0.0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        # Pick for the return place to ensure reachability throughout the task.
        # Mid-height grasp is stable for tilting.
        held, why = pick_for(r, cup1, dest_cup1, at='mid')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # The TCP X-axis points in the direction of the pour when rotating around Y.
        # We determine the pour direction based on the robot's current TCP rotation.
        # First, get a vertical TCP pose.
        p_vertical_ref = np.array([cup2.center[0], cup2.center[1], cup2.top + 0.05])
        p_tcp_vert, R_tcp_vert = held.tcp_for(p_vertical_ref, turn=0)
        
        # Pour direction is the TCP X-axis (the direction the cup will tilt toward).
        u_pour = R_tcp_vert[:, 0]
        
        # Offset the Cup 1 center slightly backwards along the pour direction.
        # This ensures that when the cup tilts, the rim is centered over Cup 2.
        offset_dist = 0.025 # 2.5 cm
        p_pour_ref = np.array([
            cup2.center[0] - offset_dist * u_pour[0],
            cup2.center[1] - offset_dist * u_pour[1],
            cup2.top + 0.015 # Low enough to pour, high enough to avoid rim collision
        ])
        
        # Calculate TCP pose for the pouring reference point.
        p_tcp_pour, R_tcp_pour = held.tcp_for(p_pour_ref, turn=0)
        
        # Approach and move to the pouring position.
        # Use a higher hover first to avoid any collision.
        p_tcp_hover = p_tcp_pour + np.array([0, 0, 0.05])
        r.move_line(p_tcp_hover, R_tcp_pour, 2.0)
        r.move_line(p_tcp_pour, R_tcp_pour, 2.0)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Tilt the cup significantly (approx 125 degrees) around the gripper Y-axis.
        tilt_angle = 2.2 
        R_rot = rot(np.array([0, 1, 0]), tilt_angle)
        R_tilt = R_tcp_pour @ R_rot
        
        # Execute tilt.
        r.move_line(p_tcp_pour, R_tilt, 2.0)
        
        # Hold for a few seconds to ensure beads pour out.
        r.hold(3.0)
        
        # Slightly move forward/backward during the pour to encourage flow, as seen in demo.
        p_forward = p_tcp_pour + 0.01 * u_pour
        r.move_line(p_forward, R_tilt, 2.0)
        r.move_line(p_tcp_pour, R_tilt, 2.0)
        
        # Return cup to vertical before moving away.
        r.move_line(p_tcp_pour, R_tcp_pour, 2.0)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # Return the cup to its original position using put().
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final check.
    check_in(r, 'cup', dest_cup1)
    
    return None

