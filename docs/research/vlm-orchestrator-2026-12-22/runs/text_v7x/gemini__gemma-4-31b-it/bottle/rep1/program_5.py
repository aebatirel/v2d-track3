from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle (lying on its side).
    3. Reorient the bottle to be vertical (neck up).
    4. Place the bottle on the coaster.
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
        # We need the bottle to be vertical. For a vertical bottle, 
        # the reference point (underside center) is the center of the foot.
        dest_bot = place_on(coaster, bottle)
        
        # To stand a lying bottle up using wrist pitch (reorient), 
        # the bottle's axis MUST be aligned with the robot's radial plane.
        # This means the jaws must be tangential to the radial vector.
        phi = np.arctan2(bottle.center[1], bottle.center[0])
        
        # We use a custom grasp search to ensure the axis is radial.
        def find_radial_grasp(attempt):
            # Try tangential azimuths to ensure the long axis is radial.
            az_options = [phi + np.pi/2, phi - np.pi/2]
            # We want to grasp the bottle near its middle.
            # Height z is approximately half the bottle's width.
            z_grasp = bottle.top / 2
            
            # Search for a grasp that can be reoriented to vertical and then put on the coaster.
            for az in az_options:
                plan = plan_grasp(
                    r, 
                    bottle.center, 
                    bottle.width, 
                    bottle.top, 
                    z=z_grasp, 
                    az=az, 
                    ref=bottle.center, 
                    later=[dest_bot.poses(bottle)[0]]
                )
                if plan.ok:
                    return plan
            # Fallback to generic pick_for if custom search fails.
            return plan_grasp(r, bottle.center, bottle.width, bottle.top, z=z_grasp, az=phi)

        # Use pick() with our custom find function.
        held_bot, why = pick(r, find_radial_grasp, retries=1)
        if held_bot is None:
            return s.fail(why)
        
        # Calculate the reorient angle to make the neck point up.
        # u is the unit vector from foot (a) to neck (b).
        u = bottle.rod.u
        r_vec = radial(bottle.center)
        dot = u @ r_vec
        
        # dot > 0: neck is further from base than foot. 
        # dot < 0: neck is closer to base than foot.
        # reorient angle > 0 turns the part's top towards the base.
        # To bring the neck up:
        # If neck is "out" (dot > 0), tilt "away" from base (angle < 0).
        # If neck is "in" (dot < 0), tilt "towards" base (angle > 0).
        angle = np.pi/2 if dot < 0 else -np.pi/2
        
        # Reorient the bottle to be vertical.
        # We do this before moving to the coaster to ensure reachability.
        # We use pivot='grip' to rotate around the TCP.
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            # If reorient fails, it might be the position; try moving slightly.
            r.move_line(r.tcp() + np.r_[0, 0, 0.02]) 
            why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
            if why:
                return s.fail(why)
        
        # Finally, place the standing bottle on the coaster.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

