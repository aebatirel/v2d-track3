from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it into a free slot 
    of a dish rack, standing on its edge.

    Analysis:
    The primary challenge in this task is the transition from a flat plate to a 
    vertical one and the precise insertion into a narrow slot. The 'place_in_gap' 
    helper in lib4 is designed specifically for this sequence: it handles 
    the edge-pinch grasp, the reorientation (pi/2 pitch), the carry with clearances, 
    the visual correction using 'look_held', and the compliant descent.

    To maximize success across randomized scenes:
    1. Target the slot nearest to the arm's base (index 0) whenever possible, 
       as this is the most reachable part of the rack.
    2. Use parameters from the video data (sk) to set appropriate clearances 
       and speeds for the insertion.
    3. Use a higher 'lift' during the initial pick to ensure the plate is clear 
       of the table before the wrist begins the pitch motion.
    """

    # 1. Perception: Locate the plate and the dish rack
    with step(r, 'perception') as s:
        sc = see(r)
        plate = sc.find('disc')
        rack = sc.find('rack')
        
        if plate is None or rack is None:
            return s.fail('perception')
            
        # Verify there is at least one free slot in the rack
        if not rack.rack.free:
            return s.fail('perception')
        
        s.note(plate_radius=plate.radius, free_slots=rack.rack.free)

    # 2. Extract parameters from video measurements (sk)
    # The 'sk' values for clearances are normalized by dish height.
    # For a plate standing on its edge, the height is its diameter.
    plate_diam = plate.radius * 2
    enter_clear = sk['clearance_at_enter_over_dish_height'] * plate_diam
    hover_clear = sk['hover_clearance_over_dish_height'] * plate_diam
    descent_speed = sk['final_descent_speed_mps']
    # TIME_SCALE is 2.0; wait time is scaled accordingly.
    wait = sk['release_wait_s'] * TIME_SCALE

    # 3. Plan the placement in the gap
    with step(r, 'plan') as s:
        # prioritize slot 0 (nearest to base) for better reachability.
        # rack.rack.free is ordered farthest-to-nearest, so index -1 is the nearest available.
        target_idx = 0 if 0 in rack.rack.free else rack.rack.free[-1]
        
        try:
            # place_in_gap creates a GapPlace that coordinates pick_for and put.
            gp = place_in_gap(
                rack, 
                plate, 
                index=target_idx, 
                enter_clear=enter_clear, 
                hover_clear=hover_clear, 
                descent_speed=descent_speed, 
                wait=wait,
                look=True
            )
        except ValueError:
            # Fallback if index targeting fails for any reason
            gp = place_in_gap(
                rack, 
                plate, 
                enter_clear=enter_clear, 
                hover_clear=hover_clear, 
                descent_speed=descent_speed, 
                wait=wait,
                look=True
            )

    # 4. Pick the plate
    # 'at=edge' is required to pick the plate by its brim so it can be stood up.
    # We increase the lift to 5cm to provide plenty of clearance for the reorientation.
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp, at='edge', lift=0.05)
        if held is None:
            return s.fail(why)

    # 5. Put the plate into the rack
    # For a GapPlace, 'put' executes the sequence:
    #   - reorient to pi/2 (stands the plate on its edge)
    #   - carry to the rack with specified clearances
    #   - look_held to correct lean and offset
    #   - compliant descent into the slot
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)

    # Final check to verify the part is in the intended location.
    check_in(r, 'disc', gp)
    
    return None
