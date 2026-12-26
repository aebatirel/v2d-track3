from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle (lying on its side).
    3. Stand the bottle upright (neck up) on the coaster.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Coaster is a flat round disc fixed to the table.
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # Cube is a block sitting on the coaster.
        cube = sc.find('block', near=coaster)
        if cube is None:
            return s.fail('perception')
        
        # Bottle is a block with rod information, lying on its side.
        # Exclude the cube and coaster.
        bottle = sc.find('block', exclude=[cube, coaster])
        if bottle is None or bottle.rod is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster.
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

    # Phase 3: Stand the bottle on the coaster.
    with step(r, 'stand_bottle') as s:
        # Define the target pose: bottle standing upright on the coaster.
        # For a standing bottle, the reference point (underside center) is the foot.
        # place_on puts the reference point on the top of the base.
        dest_bot = place_on(coaster, bottle)
        
        # pick_for will search for a grasp that is compatible with the target pose.
        # For the SO-101's wrist pitch, the bottle must be grasped such that its 
        # axis is in the robot's radial plane to be able to stand it up.
        held_bot, why = pick_for(r, bottle, dest_bot)
        if held_bot is None:
            return s.fail(why)
        
        # Move to a safe height and center before reorienting to avoid collisions.
        safe_xy = coaster.center
        safe_z = 0.15
        r.move_line(np.r_[safe_xy, safe_z], T=1.0)
        
        # Calculate the reorient angle.
        # u is the unit vector from foot to neck.
        # r_vec is the radial unit vector from base to bottle.
        u = bottle.rod.u
        r_vec = radial(bottle.center)
        dot = u @ r_vec
        
        # If the neck points away from the base (dot > 0), we tilt the wrist 
        # to bring the neck up. Based on the API, theta = pi/2 tilts the 
        # held part's axis from radial-away to vertical.
        angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # Reorient the bottle to be vertical (neck up).
        # pivot='grip' rotates around the TCP.
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            return s.fail(why)
        
        # Finally, place the standing bottle on the coaster.
        # put() handles the carry and descent to the Place's target.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

