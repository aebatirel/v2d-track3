from lib5 import *

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and place it standing on its edge 
    into a free slot of a dish rack.
    """
    
    # 1. Perceive the scene
    with step(r, 'perception') as s:
        sc = see(r)
        # The plate is described as a toy plate (flat well, brim), fitting the 'disc' kind.
        plate = sc.find('disc')
        # The dish rack fits the 'rack' kind.
        rack = sc.find('rack')
        
        if plate is None or rack is None:
            # If either the plate or the rack is not found, we cannot proceed.
            return s.fail('perception')
    
    # 2. Define the GapPlace for the dish rack
    # We use the provided video numbers from sk.
    # According to the API: 
    # - speed should be scaled by 1/TIME_SCALE (robot runs slower)
    # - durations/waits should be scaled by TIME_SCALE
    with step(r, 'plan') as s:
        try:
            # place_in_gap handles the complex logic of standing the disc on its edge,
            # calculating the arc over the rack, and using look_held for precision.
            # index=None defaults to trying free gaps farthest from the base first,
            # which helps avoid knocking out plates already in the rack.
            gp = place_in_gap(
                rack, 
                plate, 
                index=None, 
                enter_clear=sk['clearance_at_enter_over_dish_height'],
                hover_clear=sk['hover_clearance_over_dish_height'],
                descent_speed=sk['final_descent_speed_mps'] / TIME_SCALE,
                wait=sk['release_wait_s'] * TIME_SCALE,
                look=True
            )
        except ValueError as e:
            # This happens if the rack has no free gaps seen.
            return s.fail('perception')

    # 3. Pick the plate
    # pick_for with a GapPlace automatically plans an edge pinch ('at=edge') 
    # and ensures the grasp is compatible with the standing pose in the slot.
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp)
        if held is None:
            # why is a Why object (e.g., 'unreachable', 'grasp_miss')
            return s.fail(why)
    
    # 4. Put the plate into the slot
    # put with a GapPlace performs the following sequence:
    # - Reorient the plate to stand on its edge.
    # - Carry it on an arc over the rack.
    # - Use look_held to correct lean and offset.
    # - Perform a compliant descent into the gap.
    with step(r, 'put') as s:
        why = put(r, held, gp)
        if why:
            # why is usually 'dropped'
            return s.fail(why)
            
    # Task completed successfully
    return None
