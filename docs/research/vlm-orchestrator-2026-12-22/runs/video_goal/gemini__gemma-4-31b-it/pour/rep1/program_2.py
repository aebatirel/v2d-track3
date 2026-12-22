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
        cup1 = cups[0]  # Smaller cup (filled)
        cup2 = cups[1]  # Larger cup (empty)
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the destination for Cup 1 (where it was originally)
    # This ensures pick_for plans a grasp compatible with putting it back.
    dest_cup1 = place_at(cup1.center, z=0)

    # Step 2: Pick up Cup 1
    with step(r, 'pick_cup1') as s:
        held, why = pick_for(r, cup1, dest_cup1)
        if held is None:
            return s.fail(why)

    # Step 3: Move to pour position over Cup 2
    with step(r, 'move_to_pour') as s:
        # Position Cup 1 slightly above the rim of Cup 2
        # carry() expects a 3D point (x, y, z), not a Place object.
        pour_p = np.array([*cup2.center, cup2.top + 0.05])
        carry(r, held, pour_p)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Get current TCP position and the default vertical orientation for the grasp
        p = r.tcp()
        # R_vertical is the rotation where Z is down and X is at the grasp azimuth
        R_vertical = topdown_R(held.plan.az)
        
        # To pour, we tilt the cup. We rotate around the gripper's local Y-axis.
        # Rotating by pi/2 (90 degrees) typically ensures the contents empty out.
        # We use a rotation matrix around the local axis [0, 1, 0].
        R_tilted = R_vertical @ rot(np.array([0, 1, 0]), math.pi/2)
        
        # Execute the tilt
        r.move_line(p, R_tilted)
        
        # Wait for the beads to pour out
        r.hold(2.5)
        
        # Return the cup to the vertical orientation before moving back
        r.move_line(p, R_vertical)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # put() handles the move-up, move-across, and lowering sequence.
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final check to log the final state
    check_in(r, 'cup', dest_cup1)
    
    return None

