from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it into a free slot 
    of a dish rack, standing on its edge.

    Analysis:
    Previous attempts failed with 'unreachable' errors during the 'reorient' 
    phase of the 'put' sequence. The analysis of the logs showed that a manual 
    'reconfigure' step moved the TCP to a position ([0.21, 0.0, 0.17]) that 
    was too extended, restricting the wrist's ability to pitch the plate from 
    flat to vertical.

    The 'place_in_gap' helper already manages the complex sequence of 
    reorienting the plate and inserting it compliantly. The most robust 
    approach is to let the library's internal logic handle the transition, 
    ensuring the arm starts from a reachable position provided by 'pick_for'.

    We will use a slightly increased 'lift' during 'pick_for' to ensure the 
    plate is clear of the table before 'put' begins the reorientation.
    """

    # 1. Perception: Locate the plate and the dish rack
    with step(r, 'perception') as s:
        sc = see(r)
        plate = sc.find('disc')
        rack = sc.find('rack')
        
        if plate is None or rack is None:
            return s.fail('perception')
            
        # Verify there is at least one free slot
        if not rack.rack.free:
            return s.fail('perception')
        
        s.note(plate_radius=plate.radius, free_slots=rack.rack.free)

    # 2. Extract parameters from video measurements (sk)
    # These values are normalized by dish height; for a plate, use its diameter.
    plate_diam = plate.radius * 2
    enter_clear = sk['clearance_at_enter_over_dish_height'] * plate_diam
    hover_clear = sk['hover_clearance_over_dish_height'] * plate_diam
    descent_speed = sk['final_descent_speed_mps']
    # TIME_SCALE is 2.0 per API specs
    wait = sk['release_wait_s'] * TIME_SCALE

    # 3. Plan the placement in the gap
    with step(r, 'plan') as s:
        # To maximize reachability, we prefer the slot nearest to the base (index 0).
        # If slot 0 is occupied, we take the first available free slot.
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
            # Fallback in case index targeting fails for any reason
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
    # Use 'at=edge' for the required edge pinch.
    # Increasing lift to 5cm to provide more clearance for the initial pitch.
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp, at='edge', lift=0.05)
        if held is None:
            return s.fail(why)

    # 5. Put the plate into the rack
    # For a GapPlace, 'put' performs the following internal sequence:
    #   a) reorient(angle=pi/2) - stands the plate up on its edge.
    #   b) carry over the rack with specified clearances.
    #   c) look_held - corrects lean and offset using the camera.
    #   d) compliant descent - slides the plate into the slot.
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)

    # Final check to ensure the plate is standing in the intended location.
    check_in(r, 'disc', gp)
    
    return None

