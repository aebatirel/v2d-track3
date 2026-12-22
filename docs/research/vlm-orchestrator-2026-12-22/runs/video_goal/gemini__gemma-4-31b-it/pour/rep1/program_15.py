from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large) and return Cup 1 to its 
    original position, matching the demonstration video.
    
    The robot identifies the smaller cup (Cup 1) as the source and the larger cup 
    (Cup 2) as the destination. It picks up Cup 1, moves it over Cup 2, tilts it 
    to pour the beads, and then places Cup 1 back in its original position.
    """
    
    # Step 1: Perception - Identify the two cups
    with step(r, 'perception') as s:
        # Fold arm to clear camera view
        r.home()
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Cup 1 is smaller (radius 21-25mm), Cup 2 is larger (radius 33-40mm)
        # We sort by radius to ensure cup1 is the smaller one.
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup1 = sorted_cups[0]  # Source (small)
        cup2 = sorted_cups[1]  # Destination (large)
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Reference place for Cup 1 to return to
    dest_cup1 = place_at(cup1.center, z=0.0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        # Plan grasp for the return place to ensure reachability during put_down
        held, why = pick_for(r, cup1, dest_cup1, at='mid')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position
    # Define a pour position above Cup 2
    with step(r, 'move_to_pour') as s:
        # target position for the underside (reference point) of Cup 1
        p_pour_ref = np.array([*cup2.center, cup2.top + 0.05])
        tcp_p, tcp_R = held.tcp_for(p_pour_ref, turn=0)
        
        # Move to a safe hover height first to avoid colliding with Cup 2's rim
        p_hover_ref = np.array([*cup1.center, 0.2])
        tcp_h, tcp_Rh = held.tcp_for(p_hover_ref, turn=0)
        
        r.move_line(tcp_h, tcp_Rh, 2.0)
        r.move_line(tcp_p, tcp_R, 2.0)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Calculate pour direction vector (from Cup 1 to Cup 2)
        v_dir = np.array([cup2.center[0] - cup1.center[0], 
                          cup2.center[1] - cup1.center[1], 
                          0.0])
        dist = np.linalg.norm(v_dir)
        v_unit = v_dir / dist if dist > 0 else np.array([1.0, 0.0, 0.0])
        
        # Tilt axis is perpendicular to the pour direction and the vertical z-axis
        axis = np.cross(v_unit, np.array([0.0, 0.0, 1.0]))
        
        # Tilt the cup by roughly 110 degrees (approx 1.9 radians)
        # Applying rotation in world frame to the current TCP orientation
        R_tilt = rot(axis, 1.9) @ tcp_R
        
        # Perform tilt
        r.move_line(tcp_p, R_tilt, 2.0)
        
        # Hold to let beads flow
        r.hold(2.0)
        
        # Return to vertical orientation before moving away
        r.move_line(tcp_p, tcp_R, 2.0)

    # Step 5: Return Cup 1 to original position
    with step(r, 'put_cup1') as s:
        # Move to a safe hover height above the destination
        p_dest_hover = np.array([*dest_cup1.xy, dest_cup1.hover])
        tcp_dest_h, tcp_dest_Rh = held.tcp_for(p_dest_hover, turn=0)
        r.move_line(tcp_dest_h, tcp_dest_Rh, 2.0)
        
        # Controlled descent to the table
        # Lower expects a 3D point for the reference point
        p_dest_final = np.array([*dest_cup1.xy, dest_cup1.z])
        why_lower = lower(r, held, p_dest_final, speed=0.02)
        if why_lower:
            return s.fail(why_lower)
        
        # Let go and fold arm away
        let_go(r, held, home=True)

    # Final check
    check_in(r, 'cup', dest_cup1)
    
    return None
