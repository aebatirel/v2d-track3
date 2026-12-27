from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Stand the lying bottle upright on the coaster, neck up.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # The cube is a block sitting on the coaster.
        cube = sc.find('block', near=coaster)
        
        # The bottle is identified as the other block (rod-like).
        blocks = sc.all('block', exclude=[cube])
        bottle = None
        if blocks:
            # The bottle is identified as the block with rod attributes (end_a, end_b).
            # Use max length or just the first one that is not the cube.
            bottle = max(blocks, key=lambda p: p.length if hasattr(p, 'length') else 0)
        
        if cube is None or bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        dest_cube = place_aside(r, cube)
        if dest_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # Refresh scene for current positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Define the final destination: Bottle standing upright on the coaster.
        # The reference point for 'put' is the underside (the foot).
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Use pick_for with the final destination. 
        # The library will search for a grasp that is compatible with the vertical place.
        # A top-down grasp on the body is generally compatible with both horizontal and vertical poses.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

        # The bottle is now held but is still lying on its side.
        # We must reorient it to be vertical (neck up) before placing it.
        # To ensure the neck goes UP, we check if the neck is further from the base than the grip.
        
        # end_a is the foot, end_b is the neck.
        p_neck = np.array(bottle.end_b)
        p_grip = np.array(held_bottle.plan.info['target'])
        r_vec = p_grip - np.array([0, 0])
        
        # If (neck - grip) dot (grip - base) > 0, the neck is further from the base.
        # In this case, pitching the wrist "towards the base" (angle > 0) lifts the outer end.
        if np.dot(p_neck - p_grip, r_vec) > 0:
            angle = np.pi / 2.0
        else:
            angle = -np.pi / 2.0
            
        # Perform the reorientation while the arm is in its current (more reachable) position.
        # Pivoting around the grip is generally the safest for reachability.
        res_reorient = reorient(r, held_bottle, angle=angle, pivot='grip')
        
        if res_reorient:
            # If it fails, we might be in a kinematic singularity. Try the other direction as a fallback.
            res_reorient = reorient(r, held_bottle, angle=-angle, pivot='grip')
            if res_reorient:
                return s.fail(res_reorient)

        # Now the bottle is vertical. Lower it onto the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

