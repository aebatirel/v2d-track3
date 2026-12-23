from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it into a free slot 
    of a dish rack, standing on its edge.

    Analysis of failures in previous run:
    - 'unreachable': occurred during 'reorient' inside 'put'. This suggests that the 
      starting position after the pick was too close to the base or too high, 
      making the wrist pitch trajectory IK-unreachable.
    - 'dropped' / 'not_in_slot': The plate was either pushed out of the gripper 
      or sat on top of the fins. This often happens if the part is not perfectly 
      aligned before the descent or if the descent is too aggressive.

    Adjustments:
    1. Lower 'lift' to 0.03m. A very high lift can sometimes put the arm in a 
       stretched configuration that makes wrist pitching (reorient) harder for the IK.
    2. Increase 'hover_clear' slightly to 0.15 * diameter. This provides more 
       headroom for the 'look_held' correction to operate without the plate 
       clashing with the rack's outer walls.
    3. Reduce 'descent_speed' slightly (to 0.04 m/s) to make the compliant 
       insertion more stable.
    4. Maintain preference for slot 0 (nearest to base) to maximize reachability 
       of the final pose.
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

    # 2. Extract and refine parameters
    plate_diam = plate.radius * 2
    # Using slightly increased clearance for better alignment safety
    enter_clear = sk['clearance_at_enter_over_dish_height']   # diagnostic: in diameters, as the doc says
    hover_clear = 0.15   # diagnostic: in diameters, as the doc says 
    # Slow down descent for stability
    descent_speed = 0.04 
    # TIME_SCALE is 2.0; wait time is scaled accordingly.
    wait = sk['release_wait_s'] * TIME_SCALE

    # 3. Plan the placement in the gap
    with step(r, 'plan') as s:
        # Prioritize slot 0 (nearest to base) for better reachability.
        # rack.rack.free is ordered farthest-to-nearest, so index -1 is the nearest.
        target_idx = 0 if 0 in rack.rack.free else rack.rack.free[-1]
        
        try:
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
            # Fallback to default slot selection if specific index fails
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
    # 'at=edge' is required for the plate to stand on its edge.
    # Reduced lift to 0.03m to avoid IK issues during subsequent reorient.
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp, at='edge', lift=0.03)
        if held is None:
            return s.fail(why)

    # 5. Put the plate into the rack
    # 'put' handles the reorient, carry, visual correction, and compliant descent.
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, 'disc', gp)
    
    return None
