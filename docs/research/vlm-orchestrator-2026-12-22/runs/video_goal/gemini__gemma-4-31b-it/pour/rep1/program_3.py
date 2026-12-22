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
        # Arm home for a clear view
        r.home()
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Cup 1: smaller (filled); Cup 2: larger (empty)
        cups.sort(key=lambda c: c.radius)
        cup1 = cups[0]  # Smaller cup
        cup2 = cups[1]  # Larger cup
        
        s.note(cup1_center=cup1.center, cup2_center=cup2.center)

    # Define the place where Cup 1 should be put back
    dest_cup1 = place_at(cup1.center, z=0)

    # Step 2: Pick up Cup 1
    # We plan the grasp for the final put-down location to ensure it's reachable.
    with step(r, 'pick_cup1') as s:
        held, why = pick_for(r, cup1, dest_cup1)
        if held is None:
            return s.fail(why)

    # Step 3: Move to pouring position over Cup 2
    with step(r, 'move_to_pour') as s:
        # Position the cup centered over Cup 2's opening, slightly above its rim
        pour_p = np.array([cup2.center[0], cup2.center[1], cup2.top + 0.06])
        # Use carry to move to the pouring point
        # Since carry doesn't take a Place, we pass the target point.
        carry(r, held, pour_p)

    # Step 4: Pour the beads
    with step(r, 'pour') as s:
        # Current TCP pose
        p, R = r.tcp()
        
        # To pour, tilt the cup. 
        # In a top-down grasp, the tool Z-axis points down. 
        # Rotating around the local Y-axis tilts the cup.
        # A 90-degree (pi/2) tilt is typically sufficient to empty the contents.
        R_pour = R @ rot(np.array([0, 1, 0]), math.pi / 2)
        
        # Move the wrist to the tilted orientation (T=None is required for move_line)
        r.move_line(p, R_pour, None)
        
        # Wait for the beads to pour out
        r.hold(2.0)
        
        # Return to the vertical orientation to avoid collisions during transit
        r.move_line(p, R, None)

    # Step 5: Put Cup 1 back down
    with step(r, 'put_cup1') as s:
        # put() handles the motion sequence to place the held part at the Place
        why = put(r, held, dest_cup1)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, 'cup', dest_cup1)
    
    return None
