from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle (lying on its side).
    3. Stand the bottle upright (neck up) on the coaster.
    """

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

    # Phase 1: Clear the cube from the coaster.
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

    # Phase 2: Stand the bottle on the coaster.
    with step(r, 'pick_bottle') as s:
        # Pick the bottle using a safe aside location to get a middle grasp.
        dest_pick = place_aside(r, bottle)
        if dest_pick is None:
            return s.fail('unreachable')
        
        held_bot, why = pick_for(r, bottle, dest_pick)
        if held_bot is None:
            return s.fail(why)

    with step(r, 'stand_bottle') as s:
        # To avoid 'unreachable' IK errors during reorientation, we move to a 
        # central 'sweet spot' in the workspace, tilt the bottle, and then move to the coaster.
        safe_xy = np.array([0.15, 0.0])
        
        # Carry the bottle to a safe central position at a height that prevents collisions.
        # We align the bottle axis with its original orientation to keep it simple.
        u = bottle.rod.u
        az_u = np.arctan2(u[1], u[0])
        carry(r, held_bot, safe_xy, turn=az_u, height=0.15)
        
        # Reorient the bottle to be vertical.
        # Angle pi/2 tilts the part. Based on the API, a positive angle turns the top 
        # towards the base. We need to tilt the neck UP.
        # If the neck is 'away' from the base, a negative angle tilts it up.
        # We check the dot product of the bottle axis u and the radial vector at safe_xy.
        v_radial = safe_xy / np.linalg.norm(safe_xy)
        dot = u @ v_radial
        
        # If dot > 0, the neck is further from the base. 
        # If dot < 0, the foot is further from the base.
        # Pivot around 'grip' (TCP) to maximize reachability.
        angle = -np.pi/2 if dot > 0 else np.pi/2
        
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            return s.fail(why)
        
        # Now the bottle is vertical. The reference point is the middle of its underside (foot).
        # We carry the vertical bottle to the coaster and lower it.
        # Since we are not using a formal Place object for the vertical part (to avoid 
        # pick_for re-planning), we use carry and lower.
        carry(r, held_bot, coaster.center, height=0.15)
        
        # Lower it to the coaster top.
        # The reference point is the foot. The coaster top is at coaster.top.
        # We use r.move_line for the final descent to ensure precision.
        current_tcp = r.tcp()
        # When vertical, the reference point (foot) is length/2 below the TCP.
        # Target: foot at coaster.top => TCP at coaster.top + length/2.
        target_z = coaster.top + (bottle.length / 2.0)
        target_tcp = np.r_[coaster.center, target_z]
        
        ok, off = r.move_line(target_tcp, T=1.0)
        if not ok:
            s.note(move_line_failed=True)
        
        # Final release
        r.open(held_bot.plan.gap_open)
        r.lift(0.05)
        r.home()

    return None


