from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it into a free slot 
    of a dish rack, standing on its edge.

    Analysis:
    Previous 'unreachable' errors occurred during the 'reorient' phase inside 'put'.
    The SO-101 is a 5-axis arm; wrist pitch is limited, especially when the arm 
    is near its maximum extension. The previous 'safe_pos' [0.20, 0.0, 0.20] 
    placed the TCP too far from the base, restricting the wrist's ability 
    to pitch the plate from 0 (flat) to 90 degrees (standing).
    
    To solve this, we move the TCP to a more 'neutral' and retracted position 
    closer to the base before starting the 'put' sequence. This gives the 
    kinematic chain more flexibility to execute the reorientation.
    """
    
    # 1. Perception: Find the plate and the dish rack
    with step(r, 'perception') as s:
        sc = see(r)
        plate = sc.find('disc')
        rack = sc.find('rack')
        
        if plate is None or rack is None:
            return s.fail('perception')
            
        # Check if there are any free slots
        if not rack.rack.free:
            return s.fail('perception')
        
        s.note(plate_radius=plate.radius, free_slots=rack.rack.free)

    # 2. Setup Parameters from video numbers (sk)
    plate_diam = plate.radius * 2
    enter_clear = sk['clearance_at_enter_over_dish_height'] * plate_diam
    hover_clear = sk['hover_clearance_over_dish_height'] * plate_diam
    descent_speed = sk['final_descent_speed_mps']
    # TIME_SCALE = 2.0 as per API
    wait = sk['release_wait_s'] * TIME_SCALE

    # 3. Create the gap place plan
    # Use the nearest available slot (index 0) to minimize travel distance 
    # and maximize reachability during the insertion.
    with step(r, 'plan') as s:
        # Prefer slot 0, otherwise use the first available free slot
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
            # Fallback if index targeting fails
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
    # Use a sufficient lift to clear the table immediately.
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp, at='edge', lift=0.05)
        if held is None:
            return s.fail(why)

    # 5. Safe Reconfiguration
    # Moving the TCP to a retracted, neutral position [0.15, 0.0, 0.15].
    # This avoids the arm being fully extended during the 'reorient' 
    # phase of 'put', which previously caused 'unreachable' failures.
    with step(r, 'reconfigure') as s:
        # Retracted position within the 12-25cm reach zone.
        # Z=0.15 is high enough to clear the plate's radius (approx 0.05m) 
        # while it is held flat.
        safe_pos = [0.15, 0.00, 0.15] 
        try:
            # Move while maintaining the grasp azimuth to avoid wrist roll.
            r.move_line(safe_pos, topdown_R(held.plan.az), T=1.0)
        except Exception as e:
            s.note(f"Reconfigure move failed: {e}")
            # Proceed anyway; the original pick pose might be reachable.

    # 6. Put the plate into the rack
    # 'put' for GapPlace will execute:
    #   a) reorient(pivot='grip', angle=pi/2) -> stand the plate up
    #   b) carry over the rack
    #   c) look_held and correct lean/offset
    #   d) compliant insertion into the slot
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)

    # Final verification check
    check_in(r, 'disc', gp)
    
    return None
