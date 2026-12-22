from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    The task is to pour the contents (beads) from Cup 1 (smaller) into Cup 2 (larger),
    following the actions demonstrated in the video.
    """
    
    # Step 1: Perception - Identify the two cups
    with step(r, 'perception') as s:
        # Ensure the arm is out of the way for a clear look
        r.home()
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Differentiate Cup 1 (small, filled) and Cup 2 (large, empty) by radius
        # Cup 1 radius: 21-25 mm; Cup 2 radius: 33-40 mm
        cups.sort(key=lambda c: c.radius)
        cup1 = cups[0]  # Smaller cup
        cup2 = cups[1]  # Larger cup
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the destination for Cup 1 (where it was originally)
    # We use this in pick_for so the robot plans a grasp compatible with putting it back.
    dest_cup1 = place_at(cup1.center, z=0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        held, why = pick_for(r, cup1, dest_cup1)
        if held is None:
            return s.fail(why)

    # Step 3: Move to pour position over Cup 2
    with step(r, 'move_to_pour') as s:
        # Position Cup 1 slightly above the rim of Cup 2
        pour_place = place_at(cup2.center, z=cup2.top + 0.05)
        # carry is a v2 function that handles the transition
        carry(r, held, pour_place)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Get current TCP position and the orientation for a vertical cup
        p = r.tcp()
        R_vertical = topdown_R(held.plan.az)
        
        # To pour, we tilt the cup. Rotating around the local Y-axis of the gripper 
        # (which is perpendicular to the arm's radial direction) will tilt the cup.
        # We rotate by 90 degrees (pi/2) to ensure the beads pour out.
        R_tilted = R_vertical @ rot(np.array([0, 1, 0]), math.pi/2)
        
        # Move to the tilted orientation
        r.move_line(p, R_tilted)
        
        # Wait for the beads to pour out. r.hold(T) is used to wait in the simulation.
        r.hold(2.0)
        
        # Return the cup to the vertical orientation
        r.move_line(p, R_vertical)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # put() handles the move-up, move-across, and lowering
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final check (optional but good for logging)
    check_in(r, 'cup', dest_cup1)
    
    return None

