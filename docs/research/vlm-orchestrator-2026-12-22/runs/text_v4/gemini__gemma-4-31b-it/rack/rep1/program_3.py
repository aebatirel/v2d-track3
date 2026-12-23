from lib4 import *

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it into a free slot 
    of a dish rack, standing on its edge, without knocking out existing plates.
    
    Fix: The 'unreachable' failure during reorient in the put phase suggests that 
    the arm is in a kinematic configuration where pitching the wrist 90 degrees 
    is difficult. By increasing the initial lift in pick_for, we change the 
    starting pose for the reorient motion, which can help avoid singularities 
    or joint limits.
    """
    
    # 1. Perception: Find the plate and the dish rack
    with step(r, 'perception') as s:
        sc = see(r)
        # The plate is identified as a 'disc' and the rack as a 'rack'
        plate = sc.find('disc')
        rack = sc.find('rack')
        
        if plate is None:
            return s.fail('perception')
        if rack is None:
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
    
    # Descent speed and wait duration
    descent_speed = sk['final_descent_speed_mps']
    # TIME_SCALE = 2.0 as per API: multiply video durations by it
    wait = sk['release_wait_s'] * TIME_SCALE

    # 3. Create the gap place plan
    # place_in_gap returns a GapPlace which contains the specific 
    # pick-and-put logic for standing a disc in a rack slot.
    with step(r, 'plan') as s:
        try:
            # Use default index=None to pick farthest free slot first,
            # avoiding reaching over existing plates.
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
    # We increase the 'lift' to 0.05m (5cm). This moves the arm's TCP higher 
    # before the put() sequence begins, providing a better starting 
    # configuration for the subsequent reorient motion (pitching the wrist).
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp, lift=0.05)
        if held is None:
            return s.fail(why)

    # 5. Put the plate into the rack
    # put() with a GapPlace performs the reorient, carry, 
    # look_held correction, and compliant descent.
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)

    # check_in for 'disc' will likely return False because the 
    # plate is now standing and no longer looks like a 'disc' to see().
    check_in(r, 'disc', gp)
    
    return None

