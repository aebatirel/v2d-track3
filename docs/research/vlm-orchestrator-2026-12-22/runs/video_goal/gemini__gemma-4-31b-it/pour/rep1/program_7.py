from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large), following the demonstration.
    Cup 1: smaller radius, holds beads.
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
        
        # Cup 1 is smaller, Cup 2 is larger based on task description
        # Cup 1: 21-25 mm radius, Cup 2: 33-40 mm radius
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup1 = sorted_cups[0]  # Smaller cup (source)
        cup2 = sorted_cups[1]  # Larger cup (destination)
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the return place for Cup 1 to match the demo end state
    dest_cup1 = place_at(cup1.center, z=0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        # Using 'mid' grasp instead of 'rim' for significantly better stability
        # to prevent the cup from slipping during the tilt.
        held, why = pick_for(r, cup1, dest_cup1, at='mid')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # We set the reference point (underside) of Cup 1 above the rim of Cup 2.
        # Since we are grasping at the middle, the bottom of the cup will 
        # rotate upwards during the tilt.
        pour_z = cup2.top + 0.04 
        p_pour = np.array([cup2.center[0], cup2.center[1], pour_z])
        
        # Calculate the TCP pose for the held part to be at p_pour
        p_tcp, R_tcp = held.tcp_for(p_pour, turn=0)
        
        # Execute move slowly to ensure stability
        r.move_line(p_tcp, R_tcp, 2.0)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Tilt the cup by rotating the TCP around its local Y-axis.
        # We tilt slightly more than 90 degrees (approx 108 deg) to ensure 
        # all beads flow out, as seen in successful pours.
        tilt_angle = math.pi * 0.6 
        R_rot = rot(np.array([0, 1, 0]), tilt_angle)
        R_tilt = R_tcp @ R_rot
        
        # Tilt down slowly
        r.move_line(p_tcp, R_tilt, 2.0)
        
        # Wait for the beads to finish flowing
        r.hold(2.5)
        
        # Tilt back up slowly to vertical
        r.move_line(p_tcp, R_tcp, 2.0)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # Put the cup back at its original position
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final verification to ensure Cup 1 is back in place
    check_in(r, 'cup', dest_cup1)
    
    return None

