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
        # Find the cube: it's the block nearest to the coaster
        cube = sc.find('block', near=coaster)
        # Find the bottle: it's a 'rod' (long round part lying down) or a long 'block'
        bottle = sc.find('rod', exclude=[cube])
        if bottle is None:
            # Fallback to finding a long block if 'rod' wasn't identified
            for p in sc.all('block', exclude=[cube]):
                if p.length > 0.05:
                    bottle = p
                    break
        
        if coaster is None or cube is None or bottle is None:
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
        # Refresh scene to get current positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Define the target place: standing upright on the coaster
        # reference point for a standing bottle is the middle of its foot's underside
        dest_bottle = place_on(coaster, bottle, depth=0.0)
        
        # pick_for will search for a grasp that allows the bottle to be placed
        # standing up at the destination.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

        # Calculate the pivot point (the foot) and the axis for reorientation
        if bottle.rod:
            foot_xy = bottle.rod.a
            u = bottle.rod.u
        else:
            # If it's a generic block, we assume axis is the long dimension
            # and we need to identify which end is the foot.
            # For this task, the bottle is expected to be a 'rod'.
            foot_xy = bottle.center - (bottle.length / 2.0) * bottle.axis
            u = bottle.axis

        # Determine the direction of tilt for reorient.
        # The SO-101 wrist pitches in the radial plane.
        # angle > 0 turns the part's top towards the base.
        # We want the foot (pivot) to stay and the neck (u direction) to go up.
        radial_vec = radial(bottle.center)
        # If the neck (u) points away from the base, positive angle lifts it up.
        angle = np.pi / 2.0 if np.dot(u, radial_vec) > 0 else -np.pi / 2.0
        
        # Stand the bottle up from lying to vertical
        # Pivot is the foot on the table
        res = reorient(r, held_bottle, angle=angle, pivot=np.r_[foot_xy, 0])
        if res:
            return s.fail(res)

        # Place the now-vertical bottle onto the coaster
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

