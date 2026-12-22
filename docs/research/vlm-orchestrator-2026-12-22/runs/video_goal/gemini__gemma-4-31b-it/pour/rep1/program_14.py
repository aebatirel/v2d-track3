from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large) and return Cup 1 to its 
    original position, matching the demonstration video.
    
    The person in the video holds both cups, but the robot has one arm. 
    The robot will pick up Cup 1 and pour it into the stationary Cup 2.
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
    dest_cup1 = place_at(cup1.center, z=0.0, gap=0.0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        # Pick for the return place to ensure reachability.
        # Using 'mid' height as it's generally more stable for tilting.
        held, why = pick_for(r, cup1, dest_cup1, at='mid')
        if held is None:
            return s.fail(why)

    # Step 3: Calculate Pouring Geometry
    # Pour direction vector from Cup 1 to Cup 2 in 3D
    v_dir = np.array([cup2.center[0] - cup1.center[0], 
                      cup2.center[1] - cup1.center[1], 
                      0.0])
    dist = np.linalg.norm(v_dir)
    v_unit = v_dir / dist if dist > 0 else np.array([1.0, 0.0, 0.0])
    
    # Tilt axis is perpendicular to the pour direction and the vertical
    # This axis ensures that a positive rotation tilts the cup towards Cup 2
    axis_world = np.cross(v_unit, np.array([0.0, 0.0, 1.0]))
    
    # Target position for the bottom of the cup during pouring.
    # Bottom is placed slightly above Cup 2's rim to ensure beads pour in.
    p_pour_xy = np.array(cup2.center)
    z_pour = cup2.top + 0.05 
    p_pour_ref = np.array([p_pour_xy[0], p_pour_xy[1], z_pour])
    
    # Get a vertical TCP pose at this reference point
    p_tcp_vert, R_tcp_vert = held.tcp_for(p_pour_ref, turn=0)

    # Step 4: Move to pouring position
    with step(r, 'move_to_pour') as s:
        # Move to a safe hover height first to avoid collisions
        p_tcp_hover = p_tcp_vert + np.array([0, 0, 0.05])
        r.move_line(p_tcp_hover, R_tcp_vert, 2.0)
        r.move_line(p_tcp_vert, R_tcp_vert, 2.0)

    # Step 5: Pour the beads
    with step(r, 'pour') as s:
        # Tilt angle: approx 115 degrees (2.0 rad).
        # The rotation pivots around the mid-grasp, moving the rim down and bottom up.
        theta = 2.0 
        R_tilt = rot(axis_world, theta) @ R_tcp_vert
        
        # Perform the tilt slowly to ensure stability
        r.move_line(p_tcp_vert, R_tilt, 2.0)
        
        # Hold to let beads flow
        r.hold(2.0)
        
        # Return cup to vertical before moving away
        r.move_line(p_tcp_vert, R_tcp_vert, 2.0)

    # Step 6: Put Cup 1 back down
    # To avoid 'dropped' errors caused by internal IK issues in put(), 
    # we manually carry and lower the part.
    with step(r, 'put_cup1') as s:
        # Manually carry to a safe height above destination
        # This bypasses the potential instability of the put() move_object logic
        p_target_hover = np.array([dest_cup1.xy[0], dest_cup1.xy[1], dest_cup1.hover])
        p_tcp_target_hover, R_tcp_target_hover = held.tcp_for(p_target_hover, turn=0)
        
        r.move_line(p_tcp_target_hover, R_tcp_target_hover, 2.0)
        
        # Use lower() for a controlled descent
        # lower() is typically more stable than the full put() logic
        why_lower = lower(r, held, dest_cup1, speed=0.02)
        if why_lower:
            return s.fail(why_lower)
        
        # Let go and move away
        let_go(r, held, home=True)

    # Final check to ensure Cup 1 is back.
    check_in(r, 'cup', dest_cup1)
    
    return None

