from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large), following the demonstration.
    Cup 1 is the smaller cup (radius 21-25 mm), Cup 2 is the larger cup (radius 33-40 mm).
    """
    
    # Step 1: Perception - Identify the two cups
    with step(r, 'perception') as s:
        # Ensure arm is out of the way for a clear view
        r.home()
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Cup 1: smaller (filled); Cup 2: larger (empty)
        # Sorting by radius as specified in the task description
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup1 = sorted_cups[0]  # Smaller cup
        cup2 = sorted_cups[1]  # Larger cup
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the place where Cup 1 should be put back (its original position)
    dest_cup1 = place_at(cup1.center, z=0)

    # Step 2: Pick up Cup 1
    # We plan the grasp for the final put-down location and use 'rim' to match the video
    with step(r, 'pick_cup1') as s:
        held, why = pick_for(r, cup1, dest_cup1, at='rim')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # The reference point for a cup is the middle of its underside.
        # We want the rim of Cup 1 to be slightly above the rim of Cup 2.
        # Rim height of Cup 1 is cup1.top.
        # Target rim height = cup2.top + 0.05m.
        # Underside target z = (cup2.top + 0.05) - cup1.top.
        pour_z = cup2.top - cup1.top + 0.05
        pour_p = np.array([cup2.center[0], cup2.center[1], pour_z])
        
        # Use carry to move the held part's reference point to pour_p
        carry(r, held, pour_p)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Get the current TCP pose to calculate the tilt.
        # We use indexing instead of unpacking to avoid ValueError if r.tcp() returns > 2 values.
        tcp_data = r.tcp()
        p = tcp_data[0]
        R = tcp_data[1]
        
        # To pour, we tilt the cup. With a top-down rim grasp, 
        # the TCP Z-axis is roughly aligned with the cup's axis.
        # Rotating around the local Y-axis tilts the cup effectively.
        R_pour = R @ rot(np.array([0, 1, 0]), math.pi / 2)
        
        # Execute the tilt
        r.move_line(p, R_pour, None)
        
        # Wait for the beads to pour out
        r.hold(2.0)
        
        # Return the cup to the vertical orientation
        r.move_line(p, R, None)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # put() handles the motion sequence to place the held part at the Place
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final verification: ensure a cup is back at its position
    check_in(r, 'cup', dest_cup1)
    
    return None
