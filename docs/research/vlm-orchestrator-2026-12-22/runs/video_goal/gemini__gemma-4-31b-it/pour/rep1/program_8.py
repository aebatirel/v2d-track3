from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large), following the demonstration.
    Cup 1: smaller radius, contains beads.
    Cup 2: larger radius, empty.
    """
    
    # Step 1: Perception - Identify the two cups
    with step(r, 'perception') as s:
        # Arm folded out of camera view for a clear look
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
        # 'mid' grasp is chosen for stability during the tilting operation.
        # This provides a more centered rotation axis.
        held, why = pick_for(r, cup1, dest_cup1, at='mid')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # To ensure the mouth of Cup 1 actually enters the volume of Cup 2 when tilted,
        # we must lower the reference point (underside). 
        # If the rotation center (midpoint) is too high, the mouth stays above the rim.
        # Calculating for mid-grasp (~3.25cm from bottom) and ~120deg tilt:
        # z_mouth_after_tilt = z_mid + 0.0325 * cos(120deg) = z_mid - 0.016.
        # To get z_mouth_after_tilt < cup2.top, we need z_mid < cup2.top + 0.016.
        # Since z_mid = pour_z + 0.0325, we need pour_z < cup2.top - 0.0165.
        pour_z = cup2.top - 0.03 
        p_pour = np.array([cup2.center[0], cup2.center[1], pour_z])
        
        # Generate TCP pose to place the cup's reference point at p_pour
        p_tcp, R_tcp = held.tcp_for(p_pour, turn=0)
        
        # Move to the pouring position
        r.move_line(p_tcp, R_tcp, 2.0)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Tilt the cup by rotating around the local Y-axis (the axis of the gripper jaws).
        # A tilt of ~125 degrees (2.18 rad) ensures all beads flow out.
        tilt_angle = 2.18 
        R_rot = rot(np.array([0, 1, 0]), tilt_angle)
        R_tilt = R_tcp @ R_rot
        
        # Execute tilt slowly to avoid splashing or slipping
        r.move_line(p_tcp, R_tilt, 2.0)
        
        # Wait for beads to settle in the destination cup
        r.hold(2.5)
        
        # Return cup to vertical position
        r.move_line(p_tcp, R_tcp, 2.0)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # Put the cup back at its original position as shown in the demo
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, 'cup', dest_cup1)
    
    return None

