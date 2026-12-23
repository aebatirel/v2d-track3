from lib4 import *

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it into a free slot 
    of a dish rack, standing on its edge, without knocking out existing plates.

    Analysis of previous failures:
    1. 'unreachable' during reorient: This occurs when the robot's kinematic configuration
       at the start of the reorient motion (immediately after the pick lift) 
       makes the 90-degree wrist pitch unreachable. Increasing the 'lift' 
       parameter in pick_for moves the arm to a more favorable configuration.
    2. 'dropped': Occurs when the plate is not standing correctly or slips. 
       Reducing the descent speed and increasing the release wait can 
       improve seating stability.
    """
    
    # 1. Perception: Find the plate and the dish rack
    with step(r, 'perception') as s:
        sc = see(r)
        # Plate is a 'disc', rack is a 'rack'
        plate = sc.find('disc')
        rack = sc.find('rack')
        
        if plate is None or rack is None:
            return s.fail('perception')
            
        # Ensure there is at least one free slot in the rack
        if not rack.rack.free:
            return s.fail('perception')
        
        s.note(plate_radius=plate.radius, free_slots=rack.rack.free)

    # 2. Setup Parameters from video numbers (sk)
    # Measurements are based on the dish's diameter for this task
    plate_diam = plate.radius * 2
    
    # Clearances provided as fractions of diameter in sk
    enter_clear = sk['clearance_at_enter_over_dish_height'] * plate_diam
    hover_clear = sk['hover_clearance_over_dish_height'] * plate_diam
    
    # Descent speed: slightly reduced from sk to prevent slipping or knocking
    descent_speed = sk['final_descent_speed_mps'] * 0.8
    
    # Wait duration: slightly increased to ensure the robot is stable before release
    # TIME_SCALE = 2.0 as per API
    wait = sk['release_wait_s'] * TIME_SCALE * 1.2

    # 3. Create the gap place plan
    # place_in_gap handles the complex sequence: edge pick -> reorient -> carry -> look_held -> descent
    with step(r, 'plan') as s:
        try:
            # Default index=None picks the farthest free slot to avoid colliding with existing plates.
            gp = place_in_gap(
                rack, 
                plate, 
                enter_clear=enter_clear, 
                hover_clear=hover_clear, 
                descent_speed=descent_speed, 
                wait=wait,
                look=True # Use look_held to correct lean and offset
            )
        except ValueError as e:
            return s.fail(f'planning_error: {str(e)}')

    # 4. Pick the plate
    # For GapPlace, pick_for automatically uses an edge pinch ('at=edge').
    # Increased 'lift' to 0.1m (10cm). This moves the arm higher and away from the
    # table/base before the reorient (wrist pitch) begins, which helps avoid
    # joint limits or singularities that lead to 'unreachable' failures.
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp, lift=0.1)
        if held is None:
            return s.fail(why)

    # 5. Put the plate into the rack
    # put() with a GapPlace executes the reorient, carry, correction, and descent.
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)

    # Final check (thoughStanding plates may no longer be detected as 'disc')
    check_in(r, 'disc', gp)
    
    return None

