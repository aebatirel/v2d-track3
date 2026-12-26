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

    # Phase 2: Pick the bottle.
    with step(r, 'pick_bottle') as s:
        # We need a grasp that allows us to reorient the bottle to vertical.
        # pick_for usually finds a good grasp. We use a generic aside place to guide it.
        dest_pick = place_aside(r, bottle)
        if dest_pick is None:
            return s.fail('unreachable')
        
        held_bot, why = pick_for(r, bottle, dest_pick)
        if held_bot is None:
            return s.fail(why)

    # Phase 3: Stand the bottle on the coaster.
    with step(r, 'stand_bottle') as s:
        # 1. Move to a safe, reachable altitude.
        # To avoid IK failures, we use a point between the bottle and coaster.
        reorient_xy = (bottle.center + coaster.center) / 2.0
        
        # Move TCP to a height where reorienting doesn't hit the table.
        # Bottle length is ~10cm, so we need at least 5cm clearance.
        safe_z = 0.12
        r.move_line(np.r_[reorient_xy, safe_z], T=1.0)
        
        # 2. Align the bottle's axis with the radial vector from the base.
        # This allows the pitch (reorient) to move the axis from horizontal to vertical.
        az_radial = np.arctan2(reorient_xy[1], reorient_xy[0])
        turn_to(held_bot, feature='axis', az=az_radial)
        
        # 3. Determine the direction of the neck (u points from foot A to neck B).
        # If u points away from base (dot > 0), a pitch of pi/2 (away from base) makes it neck-up.
        u = bottle.rod.u
        dot = u @ np.r_[np.cos(az_radial), np.sin(az_radial)]
        angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # Perform the tilt. We pivot around 'grip' (TCP).
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            return s.fail(why)
        
        # 4. Move to the final position on the coaster.
        # When vertical, the bottle's foot is length/2 below the TCP.
        # Target: foot at coaster.top => TCP at coaster.top + length/2.
        target_z = coaster.top + (bottle.length / 2.0)
        target_tcp = np.r_[coaster.center, target_z]
        
        ok, off = r.move_line(target_tcp, T=1.0)
        if not ok:
            s.note(move_line_failed=True)
        
        # 5. Final release.
        r.open(held_bot.plan.gap_open)
        r.lift(0.05)
        r.home()

    return None

