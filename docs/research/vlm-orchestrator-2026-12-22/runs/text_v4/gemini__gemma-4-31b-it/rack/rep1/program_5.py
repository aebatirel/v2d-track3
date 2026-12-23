from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it into a free slot 
    of a dish rack, standing on its edge, without knocking out existing plates.

    Analysis of previous failures:
    The 'unreachable' failures during the 'reorient' phase of 'place_in_gap' suggest 
    that the wrist pitch required to stand the plate up is kinematically 
    unavailable at the pick-up position (the robot's current configuration).
    
    To fix this, we pick the plate using 'place_in_gap''s target plan (to ensure 
    the grasp is suitable for insertion), but we manually move the arm to a 
    "safe" reconfiguration pose (higher and more centered) before calling 'put'. 
    This changes the starting state of the 'reorient' motion, making the 
    wrist pitch more likely to be reachable.
    """
    
    # 1. Perception: Find the plate and the dish rack
    with step(r, 'perception') as s:
        sc = see(r)
        plate = sc.find('disc')
        rack = sc.find('rack')
        
        if plate is None or rack is None:
            return s.fail('perception')
            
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
    # We use index=0 (nearest slot to the base) as it is typically more 
    # reachable and reduces the distance the arm must travel with the plate.
    with step(r, 'plan') as s:
        try:
            gp = place_in_gap(
                rack, 
                plate, 
                index=0, 
                enter_clear=enter_clear, 
                hover_clear=hover_clear, 
                descent_speed=descent_speed, 
                wait=wait,
                look=True
            )
        except ValueError as e:
            # If index 0 is occupied, the library's default (index=None) will find a free one.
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
    # Use a moderate lift to get clear of the table.
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp, at='edge', lift=0.08)
        if held is None:
            return s.fail(why)

    # 5. Safe Reconfiguration
    # The 'unreachable' error occurs during reorient inside 'put'. 
    # By moving the TCP to a high, neutral position, we provide the wrist 
    # more room to pitch without hitting joint limits or singularities.
    with step(r, 'reconfigure') as s:
        # Move to a high, moderately distant pose.
        # We maintain the grasp azimuth to avoid unnecessary wrist roll.
        safe_pos = [0.20, 0.00, 0.20] 
        try:
            r.move_line(safe_pos, topdown_R(held.plan.az), T=1.0)
        except Exception as e:
            s.note(f"Reconfigure move failed: {e}")
            # If the safe pose is unreachable, we proceed and hope the original pose works.

    # 6. Put the plate into the rack
    # put() for GapPlace will now start from our safe pose, execute the reorient 
    # (about the grip), carry it over the rack, correct its lean, and insert it.
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)

    # Final verify
    check_in(r, 'disc', gp)
    
    return None
