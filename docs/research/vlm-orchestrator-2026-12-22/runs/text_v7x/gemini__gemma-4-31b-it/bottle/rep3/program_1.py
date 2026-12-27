from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle and stand it upright on the coaster (neck up).
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # The coaster is a disc
        coaster = sc.find('disc')
        # There are two block-like parts: the cube and the bottle.
        # The bottle is a long round part, often identified as a 'block' with a 'rod' record.
        all_blocks = sc.all('block')
        if coaster is None or len(all_blocks) < 2:
            return s.fail('perception')
        
        # Identify the bottle (the one with rod or the longer one)
        bottle = None
        cube = None
        for b in all_blocks:
            if b.rod is not None:
                bottle = b
            elif b.length < 0.03: # Cube is approx 2.2 cm
                cube = b
        
        # Fallback: the one not on the coaster is the bottle
        if bottle is None or cube is None:
            for b in all_blocks:
                if b.on == coaster:
                    cube = b
                else:
                    bottle = b
        
        if bottle is None or cube is None:
            return s.fail('perception')

    with step(r, 'clear_cube') as s:
        # Place cube aside to clear the coaster
        dest_cube = place_aside(r, cube)
        if dest_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # Refresh scene to get accurate positions after moving the cube
    with step(r, 'perception_refresh') as s:
        sc = see(r)
        coaster = sc.find('disc')
        bottle = sc.find('block') # the long one should be the largest block now
        if coaster is None or bottle is None:
            return s.fail('perception')
        if bottle.rod is None:
            # Try to find the bottle among all blocks if the largest isn't it
            for b in sc.all('block'):
                if b.rod is not None:
                    bottle = b
                    break
            if bottle is None:
                return s.fail('perception')

    with step(r, 'pick_bottle') as s:
        # We want to align the bottle's axis with the arm's vertical plane
        # to make reorientation (pitching) effective.
        az_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        
        # Use place_at to define a grasp that aligns the bottle axis with the coaster direction
        # and allows it to be moved over the coaster.
        dest_bottle = place_at(coaster.center, orient=('axis', az_coaster))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

    with step(r, 'stand_bottle') as s:
        # 1. Move the bottle over the coaster center
        target_xy = coaster.center
        hover_z = 0.1
        r.move_line(np.r_[target_xy, hover_z], held_bottle.R(), T=1.5)
        
        # 2. Calculate the position of the foot to use as a pivot.
        # The reference point for a rod is its middle. 
        # Foot is at bottle.rod.a. Vector from middle to foot is -u * (length/2).
        u_3d = np.r_[bottle.rod.u, 0.0]
        current_ref = held_bottle.where(r)
        # rotate the local vector u into the current world orientation of the held part
        u_world = held_bottle.R() @ u_3d
        foot_now = current_ref - (bottle.length / 2.0) * u_world
        
        # 3. Determine the pitch angle to make the neck go up.
        # reorient angle > 0 turns top towards the base.
        # If the neck (u_world) points away from the base, pitch negative to go up.
        radial_coaster = radial(target_xy)
        direction_sign = np.sign(u_world @ radial_coaster)
        # angle = -sign * pi/2 rotates the neck end up.
        angle = -direction_sign * np.pi / 2.0
        
        # Pivot the bottle from horizontal to vertical at the foot position.
        # We want the foot to end up at the coaster center.
        res = reorient(r, held_bottle, angle=angle, pivot=foot_now, to=np.r_[target_xy, 0.0])
        if res:
            return s.fail(res)
        
        # 4. Lower the bottle onto the coaster.
        # The foot is already at (target_xy, 0), but the bottle is held by the body.
        # We lower until the foot touches the coaster top.
        # The foot is at (target_xy, 0) in the reorient 'to' parameter, but the 
        # coaster has a height. Let's lower it slightly.
        why = put(r, held_bottle, place_on(coaster, bottle, depth=0.0))
        if why:
            # Since we already reoriented, put() might try to re-orient. 
            # We use put's basic logic via a Place, but we've already done the hard part.
            # If put fails, we can try a manual lower.
            r.move_line(np.r_[target_xy, coaster.top + 0.01], held_bottle.R(), T=1.0)
            r.insert(target_xy, coaster.top + 0.01, coaster.top, T=1.0, R=held_bottle.R(), search_axis=None)
            r.open(held_bottle.plan.gap_open)
            r.lift(0.05)
        
    return None

