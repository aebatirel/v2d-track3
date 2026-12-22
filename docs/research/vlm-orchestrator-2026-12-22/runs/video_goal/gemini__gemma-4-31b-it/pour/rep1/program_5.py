from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pour beads from Cup 1 (small) into Cup 2 (large), following the demonstration.
    Cup 1: radius 21-25 mm (filled with beads).
    Cup 2: radius 33-40 mm (empty).
    """
    
    # Step 1: Perception - Identify the two cups
    with step(r, 'perception') as s:
        # Ensure arm is out of the way for a clear view
        r.home()
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Cup 1 is smaller, Cup 2 is larger
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup1 = sorted_cups[0]  # Smaller cup (source)
        cup2 = sorted_cups[1]  # Larger cup (destination)
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the place where Cup 1 should be put back (its original position)
    dest_cup1 = place_at(cup1.center, z=0)

    # Step 2: Pick up Cup 1
    # Use 'rim' grasp to match the demonstration and facilitate pouring
    with step(r, 'pick_cup1') as s:
        held, why = pick_for(r, cup1, dest_cup1, at='rim')
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # We want the rim of Cup 1 to be slightly above the rim of Cup 2.
        # The reference point of Cup 1 is its underside.
        # target_rim_z = cup2.top + 0.03
        # reference_point_z = target_rim_z - cup1.top
        pour_z = cup2.top - cup1.top + 0.03
        p_pour = np.array([cup2.center[0], cup2.center[1], pour_z])
        
        # Use held.tcp_for to get the precise TCP pose (p, R) for the held part's reference point
        # this is safer than r.tcp() as it calculates the pose based on the grasp plan.
        pose_pour = held.tcp_for(p_pour, turn=0)
        p_tcp, R_tcp = pose_pour
        
        # Move the arm to the pouring pose
        r.move_line(p_tcp, R_tcp, None)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # To pour, we tilt the cup by rotating the TCP around its local Y-axis.
        # Rotating by 90 degrees (pi/2) usually empties the cup.
        R_rot = rot(np.array([0, 1, 0]), math.pi / 2)
        R_tilt = R_tcp @ R_rot
        
        # Execute the tilt motion
        r.move_line(p_tcp, R_tilt, None)
        
        # Wait for the beads to pour out
        r.hold(2.0)
        
        # Return the cup to the vertical orientation before moving away
        r.move_line(p_tcp, R_tcp, None)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # put() handles the motion sequence to place the held part at the Place
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, 'cup', dest_cup1)
    
    return None
