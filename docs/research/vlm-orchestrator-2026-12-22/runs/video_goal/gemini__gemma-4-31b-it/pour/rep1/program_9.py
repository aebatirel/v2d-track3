from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large), following the demonstration.
    The main challenge is to avoid knocking over Cup 2 while positioning Cup 1 for pouring.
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
        cup1 = sorted_cups[0]  # Source
        cup2 = sorted_cups[1]  # Destination
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the return place for Cup 1 to match the demo end state (original position)
    dest_cup1 = place_at(cup1.center, z=0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        # Use a mid-height grasp to provide a stable rotation axis for tilting.
        # The reference point (underside) is approx 3.2 cm below the TCP.
        held, why = pick_for(r, cup1, dest_cup1, at='mid')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # We want the TCP to be slightly above the rim of Cup 2 to avoid collisions.
        # Let's target TCP z = cup2.top + 0.02m.
        # Since the reference point is ~0.032m below the TCP, we set z_ref accordingly.
        z_ref = cup2.top + 0.02 - 0.032
        p_pour_ref = np.array([cup2.center[0], cup2.center[1], z_ref])
        
        # Create a hover position to avoid hitting the rim of Cup 2 during the approach.
        p_hover_ref = np.array([cup2.center[0], cup2.center[1], z_ref + 0.05])
        
        p_tcp_hover, R_tcp_hover = held.tcp_for(p_hover_ref, turn=0)
        p_tcp_pour, R_tcp_pour = held.tcp_for(p_pour_ref, turn=0)
        
        # Approach: Hover -> Pour Pose
        r.move_line(p_tcp_hover, R_tcp_hover, 2.0)
        r.move_line(p_tcp_pour, R_tcp_pour, 2.0)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Tilt the cup by rotating around the gripper's local Y-axis.
        # A tilt of 150 degrees (2.62 rad) ensures the mouth enters the cup
        # while the bottom remains safely above the rim.
        tilt_angle = 2.62 
        R_rot = rot(np.array([0, 1, 0]), tilt_angle)
        R_tilt = R_tcp_pour @ R_rot
        
        # Execute tilt
        r.move_line(p_tcp_pour, R_tilt, 2.0)
        
        # Wait for beads to pour out and settle
        r.hold(2.5)
        
        # Return cup to vertical position before moving away
        r.move_line(p_tcp_pour, R_tcp_pour, 2.0)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # Return the cup to its original position.
        # The put() function lifts the part to a hover height, ensuring it clears Cup 2.
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, 'cup', dest_cup1)
    
    return None
