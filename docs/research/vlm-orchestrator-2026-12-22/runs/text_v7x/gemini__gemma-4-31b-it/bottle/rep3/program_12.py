from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Position and align the bottle so its neck points away from the robot base.
    4. Use reorient to pivot the bottle to a vertical position.
    5. Place the bottle's foot on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # Cube is the block on the coaster. Bottle is the other block (rod).
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # Validate bottle as the rod (the long part)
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
        # Pick the bottle at its center. pick_for plans a top-down grasp across the short side.
        pick_target = place_at(bottle.center, z=0.0)
        held_bottle, why = pick_for(r, bottle, pick_target)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Verticalize the bottle
    with step(r, 'verticalize') as s:
        # 1. Define the robot's radial direction to the bottle
        phi = np.arctan2(bottle.center[1], bottle.center[0])
        u_radial = np.r_[np.cos(phi), np.sin(phi)]
        
        # 2. Move to a safe, reachable position for reorientation.
        # Previous tests showed 18cm was too far; try 15cm and a lower height.
        to_xy = 0.15 * u_radial
        to_p = np.r_[to_xy, 0.07]
        
        # 3. Align the bottle's axis with the radial vector.
        # The grasp (held_bottle.plan.az) is across the short side.
        # We want the bottle axis (phi) to be the target.
        # If the neck (rod.b) is currently pointing towards the base, rotate hand by pi.
        u_bottle = (bottle.rod.b - bottle.rod.a) / bottle.length
        phi_bottle = np.arctan2(u_bottle[1], u_bottle[0])
        
        # Target orientation: Bottle axis along phi.
        # If the neck (phi_bottle) is opposite to phi, we add pi.
        target_yaw = phi + np.pi / 2 if abs(wrap(phi_bottle - phi)) < np.pi / 2 else phi - np.pi / 2
        
        tcp_p, tcp_R = held_bottle.tcp_for(to_p, target_yaw)
        ok, off = r.move_line(tcp_p, tcp_R, T=1.5)
        if not ok:
            s.note(move_line_failed=True)

        # 4. Pitch the wrist 90 degrees to stand the bottle upright.
        # Pivot is 'grip' (TCP). With neck pointing away from base, 
        # a positive pitch (turning top towards base) rotates the neck UP.
        res = reorient(r, held_bottle, angle=np.pi / 2, pivot='grip', to=to_p)
        if res:
            return s.fail(res)

    # Phase 5: Place the vertical bottle on the coaster
    with step(r, 'put_on_coaster') as s:
        # After reorient(pi/2), the bottle is vertical.
        # The reference point for a held part is the middle of its underside.
        # For a vertical bottle, the underside is the foot.
        
        # We place the reference point (foot) directly on the coaster top.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        dest_bottle.descent_speed = 0.01 # Slow descent for stability
        
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

