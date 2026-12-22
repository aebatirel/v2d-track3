from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large), following the demonstration.
    The main challenge is to avoid knocking over Cup 2 while positioning Cup 1 for pouring,
    and ensuring Cup 1 is returned precisely to its original position.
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
        # Using sorted radius to robustly identify source and destination.
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup1 = sorted_cups[0]  # Source (small)
        cup2 = sorted_cups[1]  # Destination (large)
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the return place for Cup 1 to match the demo end state (original position)
    # We use z=0.002 to ensure a clean set-down without pushing the cup.
    dest_cup1 = place_at(cup1.center, z=0.002)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        # Use a mid-height grasp to provide a stable rotation axis for tilting.
        # pick_for ensures the grasp is compatible with the destination place.
        held, why = pick_for(r, cup1, dest_cup1, at='mid')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # We want the bottom of Cup 1 (the reference point) to be safely above the rim of Cup 2.
        # This prevents collision with Cup 2's rim during movement and tilting.
        # bottom_z = rim_of_cup2 + 3cm.
        z_ref = cup2.top + 0.03
        p_pour_ref = np.array([cup2.center[0], cup2.center[1], z_ref])
        
        # Create a hover position to avoid any accidental contact during approach.
        p_hover_ref = np.array([cup2.center[0], cup2.center[1], z_ref + 0.05])
        
        # Calculate TCP poses based on the reference point
        p_tcp_hover, R_tcp_hover = held.tcp_for(p_hover_ref, turn=0)
        p_tcp_pour, R_tcp_pour = held.tcp_for(p_pour_ref, turn=0)
        
        # Approach: Move to hover first, then descend to pour position.
        r.move_line(p_tcp_hover, R_tcp_hover, 2.0)
        r.move_line(p_tcp_pour, R_tcp_pour, 2.0)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Tilt the cup by rotating around the gripper's local Y-axis (perpendicular to grasp).
        # A tilt of ~115 degrees (2.0 rad) ensures beads pour out effectively.
        tilt_angle = 2.0 
        R_rot = rot(np.array([0, 1, 0]), tilt_angle)
        R_tilt = R_tcp_pour @ R_rot
        
        # Execute the tilt motion.
        r.move_line(p_tcp_pour, R_tilt, 2.0)
        
        # Hold the position to allow all beads to pour out.
        r.hold(2.5)
        
        # Return cup to vertical position before moving away to avoid collisions.
        r.move_line(p_tcp_pour, R_tcp_pour, 2.0)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # Return the cup to its original position.
        # put() manages the lift and vertical descent to ensure the part is seated correctly.
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final check to verify Cup 1 returned to its neighborhood.
    check_in(r, 'cup', dest_cup1)
    
    return None
