from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle.
    3. Move the bottle to a safe, reachable position in the workspace.
    4. Align the bottle with the robot's radial vector.
    5. Reorient the bottle to be vertical (neck up) using the wrist pitch.
    6. Place the vertical bottle on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Coaster is a flat round disc
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # Cube is the block on the coaster. Bottle is the other block.
        # The cube is very close to the coaster center.
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # Ensure the bottle is correctly identified (must have rod attributes)
        if bottle.rod is None:
            if cube.rod is not None:
                bottle, cube = cube, bottle
            else:
                return s.fail('perception')

    # Phase 2: Remove the cube from the coaster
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

    # Phase 3: Pick the bottle
    # Pick it with a simple target at its current center.
    pick_target = place_at(bottle.center, z=0.0)
    with step(r, 'pick_bottle') as s:
        held_bottle, why = pick_for(r, bottle, pick_target)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Prepare for standing
    with step(r, 'verticalize') as s:
        # 1. Move to a stable, reachable point in the workspace to reorient.
        # The coaster is at 24-26cm, which is the edge of the workspace.
        # Reorienting there often fails because the TCP trajectory goes too far.
        # We move to ~20cm from the base.
        phi_bottle = np.arctan2(bottle.center[1], bottle.center[0])
        reorient_xy = 0.20 * np.r_[np.cos(phi_bottle), np.sin(phi_bottle)]
        
        # We use a simple place_at to move the held part's reference point.
        # Since it's already held, we can use r.move_line or a temporary place.
        # Let's use a simple target pose.
        target_p, target_R = held_bottle.tcp_for(np.r_[reorient_xy, 0.1], phi_bottle)
        ok, off = r.move_line(target_p, target_R, T=2.0)
        if not ok:
            s.note(move_line_failed=True)

        # 2. Align the bottle's axis with the robot's radial vector.
        # This makes the subsequent wrist pitch (reorient) a clean vertical lift.
        turn_to(held_bottle, 'axis', az=phi_bottle)
        
        # 3. Determine whether to pitch positive or negative to get neck-up.
        # bottle.rod.a is the foot (thicker), bottle.rod.b is the neck (thinner).
        neck_dir = bottle.rod.b - bottle.rod.a
        # Check if neck is pointing away from the base.
        neck_is_away = np.dot(neck_dir, np.r_[np.cos(phi_bottle), np.sin(phi_bottle)]) > 0
        
        # If neck points away, a positive angle (pitching wrist away) lifts the neck.
        angle = np.pi / 2 if neck_is_away else -np.pi / 2
        
        res = reorient(r, held_bottle, angle=angle, pivot='grip')
        if res:
            return s.fail(res)

    # Phase 5: Place on the coaster
    with step(r, 'put_on_coaster') as s:
        # Now the bottle is vertical. The reference point of the held bottle 
        # is the middle of its underside (the foot).
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # We use a slow descent to ensure it stands stably.
        dest_bottle.descent_speed = 0.01
        
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
