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
    # We use a simple place_at since it's on the table.
    dest_cup1 = place_at(cup1.center, z=0.0, gap=0.0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        # Pick for the return place to ensure reachability.
        # Mid-height grasp is generally stable for tilting.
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
    axis_world = np.cross(v_unit, np.array([0.0, 0.0, 1.0]))
    
    # Target position for the bottom of the cup during pouring
    # Offset from Cup 2's center so the rim of Cup 1 is over Cup 2
    p_pour_xy = np.array(cup2.center) - 0.03 * v_unit[:2]
    # Height so the bottom of the cup is slightly above the rim of Cup 2
    z_pour = cup2.top + 0.03 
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
        # Tilt angle: approx 120 degrees (2.1 rad) to ensure beads flow
        theta = 2.1 
        # Rotate the vertical orientation around the world tilt axis
        R_tilt = rot(axis_world, theta) @ R_tcp_vert
        
        # Perform the tilt
        r.move_line(p_tcp_vert, R_tilt, 2.0)
        
        # Hold to let beads flow
        r.hold(2.0)
        
        # Small movement to encourage flow, similar to human behavior
        p_tcp_fwd = p_tcp_vert + 0.01 * v_unit
        r.move_line(p_tcp_fwd, R_tilt, 2.0)
        r.move_line(p_tcp_vert, R_tilt, 2.0)
        
        # Return cup to vertical before moving away
        r.move_line(p_tcp_vert, R_tcp_vert, 2.0)

    # Step 6: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # Return the cup to its original position using the library's put()
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final check to ensure Cup 1 is back.
    check_in(r, 'cup', dest_cup1)
    
    return None
