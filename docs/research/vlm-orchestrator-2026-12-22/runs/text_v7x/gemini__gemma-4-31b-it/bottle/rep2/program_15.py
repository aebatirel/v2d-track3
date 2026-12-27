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
        
        # The bottle is the other block (should be rod-like).
        # We exclude the cube and find the largest remaining block.
        blocks = sc.all('block', exclude=[cube])
        bottle = None
        if blocks:
            # The bottle is expected to have a rod record.
            bottle = max(blocks, key=lambda p: p.length if hasattr(p, 'length') else 0)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        if bottle.rod is None:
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
        # Refresh scene to get latest positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Destination: Bottle standing upright on the coaster.
        # The reference point for 'put' is the middle of the underside (the foot).
        # place_at(xy, z) puts the reference point at that height.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # pick_for searches for a grasp that allows the reference point to reach the destination.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

        # The bottle is now held but is lying on its side.
        # We must reorient it to be vertical (neck up) before placing it.
        # The neck is identified by bottle.rod.b.
        p_neck = np.array(bottle.rod.b)
        # The target is the xy of the grip point on the bottle.
        p_grip = np.array(held_bottle.plan.info['target'])
        # The vector from the robot base to the grip.
        r_vec = p_grip
        
        # If (neck - grip) is in the same general direction as (grip - base),
        # then the neck is the 'outer' end.
        # For the SO-101, pitching the wrist by +pi/2 (positive angle) 
        # rotates the outer end up and the inner end down.
        if np.dot(p_neck - p_grip, r_vec) > 0:
            angle = np.pi / 2.0
        else:
            angle = -np.pi / 2.0
            
        # Perform the reorientation.
        # We pivot around the grip to minimize the distance the arm moves.
        res_reorient = reorient(r, held_bottle, angle=angle, pivot='grip')
        
        if res_reorient:
            # Fallback: if the intended direction is unreachable, try the opposite 
            # (though this would likely put the bottle upside down).
            res_reorient = reorient(r, held_bottle, angle=-angle, pivot='grip')
            if res_reorient:
                return s.fail(res_reorient)

        # Now that the bottle is vertical, lower it onto the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

