from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Align the bottle's axis with the robot's radial vector.
    4. Pitch the wrist 90 degrees to make the bottle vertical (neck up).
    5. Place the bottle's foot on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # Cube is the block on the coaster. Bottle is the other block.
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # Confirm the bottle is the rod (long part)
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
    with step(r, 'pick_bottle') as s:
        # Use a generic place at its center to plan a top-down grasp across its short side.
        pick_target = place_at(bottle.center, z=0.0)
        held_bottle, why = pick_for(r, bottle, pick_target)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Verticalize the bottle
    with step(r, 'verticalize') as s:
        # 1. Define the robot's radial direction to the bottle
        phi = np.arctan2(bottle.center[1], bottle.center[0])
        u_radial = np.r_[np.cos(phi), np.sin(phi)]
        
        # 2. Move to a safe, reachable position to perform reorient.
        # 18cm radial distance, 12cm height is generally a stable workspace spot.
        to_xy = 0.18 * u_radial
        to_p = np.r_[to_xy, 0.12]
        
        # Align the hand so the bottle's axis is parallel to the radial vector.
        # If the grasp is square to the axis, TCP yaw should be phi + pi/2.
        tcp_p, tcp_R = held_bottle.tcp_for(to_p, phi + np.pi / 2)
        ok, off = r.move_line(tcp_p, tcp_R, T=2.0)
        if not ok:
            s.note(move_line_failed=True)

        # 3. Ensure the neck (end_b) points away from the robot base.
        # This ensures a positive pitch rotates the neck UP and the foot DOWN.
        u_bottle = (bottle.rod.b - bottle.rod.a) / bottle.length
        phi_bottle = np.arctan2(u_bottle[1], u_bottle[0])
        
        # We want phi_bottle to be close to phi (the radial vector).
        # If it's currently opposite (phi + pi), rotate the TCP by pi.
        if abs(wrap(phi_bottle - phi)) > np.pi / 2:
            current_p, current_R = r.tcp(), held_bottle.R()
            target_R = rot([0, 0, 1], np.pi) @ current_R
            r.move_line(current_p, target_R, T=1.0)

        # 4. Pitch the wrist 90 degrees to stand the bottle upright.
        # Pivot is 'grip' (TCP). Positive angle turns part's top towards the base.
        # Since neck is away from base, the neck will move up.
        res = reorient(r, held_bottle, angle=np.pi / 2, pivot='grip', to=to_p)
        if res:
            return s.fail(res)

    # Phase 5: Place the vertical bottle on the coaster
    with step(r, 'put_on_coaster') as s:
        # The bottle is now vertical. The reference point (the side of the body, 
        # where it was gripped) is at the same height as the grip.
        # The distance from the grip to the foot is half the bottle's length.
        z_ref = coaster.top + (bottle.length / 2)
        
        dest_bottle = place_at(coaster.center, z=z_ref)
        
        # Use a slow descent to ensure stability.
        dest_bottle.descent_speed = 0.01
        
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

