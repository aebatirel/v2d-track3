from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Rotate and reorient the bottle to be vertical (neck up).
    4. Place the vertical bottle on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Coaster is a flat round disc
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # Cube is the block on the coaster. Bottle is the other block.
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # Ensure the bottle is correctly identified as the rod-like object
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
    # Pick the bottle using a target at its current center.
    pick_target = place_at(bottle.center, z=0.0)
    with step(r, 'pick_bottle') as s:
        held_bottle, why = pick_for(r, bottle, pick_target)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Prepare for standing
    with step(r, 'verticalize') as s:
        # 1. Move to a stable, reachable point in the workspace to reorient.
        # The coaster is near the edge of the workspace (24-26cm).
        # Reorienting there can often cause IK failures.
        # We move to ~20cm from the base to perform the rotation and pitch.
        phi_bottle = np.arctan2(bottle.center[1], bottle.center[0])
        reorient_xy = 0.20 * np.r_[np.cos(phi_bottle), np.sin(phi_bottle)]
        
        # Move the held part's reference point to the reorient position.
        target_p, target_R = held_bottle.tcp_for(np.r_[reorient_xy, 0.1], phi_bottle)
        ok, off = r.move_line(target_p, target_R, T=2.0)
        if not ok:
            s.note(move_line_failed=True)

        # 2. Align the bottle's neck with the robot's radial vector (pointing away).
        # Use the original rod measurements to calculate the required turn.
        u_neck = (bottle.rod.b - bottle.rod.a) / bottle.length
        phi_neck = np.arctan2(u_neck[1], u_neck[0])
        turn_angle = phi_bottle - phi_neck
        
        current_p, current_R = r.tcp(), held_bottle.R()
        # Rotate the TCP around the world Z axis to align the neck radially.
        target_R_rot = rot([0, 0, 1], turn_angle) @ current_R
        ok_rot, off_rot = r.move_line(current_p, target_R_rot, T=1.0)
        if not ok_rot:
            s.note(rotation_failed=True)

        # 3. Determine whether to pitch the wrist to get neck-up.
        # With the neck now pointing away from the base, a positive pitch 
        # (rotating the top of the held part towards the base) will lift the 
        # neck up and bring the foot down.
        res = reorient(r, held_bottle, angle=np.pi / 2, pivot='grip')
        if res:
            return s.fail(res)

    # Phase 5: Place on the coaster
    with step(r, 'put_on_coaster') as s:
        # The bottle is now vertical. We place the foot on the coaster top.
        # place_at without an orientation goal keeps the current held orientation.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Use a slow descent to ensure the bottle is seated stably.
        dest_bottle.descent_speed = 0.01
        
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

