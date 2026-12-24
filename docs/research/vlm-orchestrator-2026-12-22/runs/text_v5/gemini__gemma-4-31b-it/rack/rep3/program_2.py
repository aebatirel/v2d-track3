from lib5 import *

def run(r, sk, **options):
    """
    Task: Pick up a magenta plate lying flat on the table and place it into a free
    slot of a cyan dish rack, standing on its edge.
    
    The `place_in_gap` helper is specifically designed for this scenario,
    managing the edge pinch grasp, the reorientation to stand the plate up,
    and the compliant descent into the rack slot.
    """
    
    # 1. Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        # The plate is a 'disc' and the rack is a 'rack'
        plate = sc.find('disc')
        rack = sc.find('rack')
        
        if plate is None:
            return s.fail('perception')
        if rack is None:
            return s.fail('perception')
            
    # 2. Plan the placing in the gap
    # We use the values provided in sk, adjusted for the robot's TIME_SCALE (2.0)
    # speed is halved, duration is doubled.
    # Clearance ratios (enter_clear, hover_clear) are used as-is.
    gp = place_in_gap(
        holder=rack,
        part=plate,
        index=None, # Default: farthest free gap to avoid knocking other plates
        enter_clear=sk['clearance_at_enter_over_dish_height'],
        hover_clear=sk['hover_clearance_over_dish_height'],
        descent_speed=sk['final_descent_speed_mps'] / TIME_SCALE,
        wait=sk['release_wait_s'] * TIME_SCALE,
        look=True
    )
    
    # 3. Pick the plate
    with step(r, 'pick') as s:
        # pick_for(r, part, gp) for a GapPlace will perform an edge pinch ('at=edge')
        held, why = pick_for(r, plate, gp)
        if held is None:
            # why is a Why object (e.g., 'unreachable', 'grasp_miss')
            return s.fail(why)
            
    # 4. Put the plate in the rack
    with step(r, 'put') as s:
        # put(r, held, gp) for a GapPlace will:
        # - stand the plate on its edge (reorient pi/2)
        # - carry it over the rack
        # - perform look_held checks to center it
        # - perform a compliant descent into the slot
        why = put(r, held, gp)
        if why:
            # why is 'dropped' if it fails
            return s.fail(why)
            
    # Final verification look
    # Note: standing plates may not be identified as 'disc' anymore by the library
    check_in(r, 'disc', gp)
    
    return None
