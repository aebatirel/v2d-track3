from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Align the bottle so the neck points away from the robot base.
    4. Pivot the bottle to a vertical position using reorient.
    5. Place the bottle's foot on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # Cube is a block on the coaster. Bottle is the other block (usually seen as rod).
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # Ensure we have the bottle correctly identified (should have rod attributes)
        if bottle.rod is None:
            if cube.rod is not None:
                bottle, cube = cube, bottle
            else:
                return s.fail('perception')
        
        # Record bottle axis (foot to neck)
        u_bottle = (bottle.rod.b - bottle.rod.a) / bottle.length
        phi_bottle = np.arctan2(u_bottle[1], u_bottle[0])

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
        # Pick the bottle at its center.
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
        # Use a height and distance that avoid IK failures. 
        # Based on previous failures, z=0.10 was too high; trying z=0.07.
        to_xy = 0.16 * u_radial
        to_p = np.r_[to_xy, 0.07]
        
        # 3. Align bottle neck to point away from the base.
        # The bottle's axis relative to the grasp is determined by the rod's geometry.
        # u_bottle was (foot -> neck).
        # We want the neck to point in the u_radial direction.
        az_grasp = held_bottle.plan.az
        # The long axis of the part is perpendicular to the jaws (az_grasp).
        # Vector from center to neck in world frame before turn:
        v_neck_init = (bottle.rod.b - bottle.center) / (bottle.length / 2)
        # Current angle of the neck relative to the grasp azimuth:
        angle_offset = np.arctan2(v_neck_init[1], v_neck_init[0]) - az_grasp
        
        # We want: target_psi + angle_offset = phi
        target_psi = phi - angle_offset
        
        tcp_p, tcp_R = held_bottle.tcp_for(to_p, target_psi)
        # Use a slower, smoother move
        ok, off = r.move_line(tcp_p, tcp_R, T=2.0)
        if not ok:
            s.note(move_line_failed=True)

        # 4. Pitch the wrist 90 degrees to stand the bottle upright.
        # Pivot is 'grip' (TCP). 
        # If the bottle axis is aligned with the radial vector (pointing away), 
        # a pitch of pi/2 (hand horizontal, pointing away) rotates the part to vertical (Z-up).
        res = reorient(r, held_bottle, angle=np.pi / 2, pivot='grip', to=to_p)
        if res:
            return s.fail(res)

    # Phase 5: Place the vertical bottle on the coaster
    with step(r, 'put_on_coaster') as s:
        # After reorient(pi/2), the bottle is vertical.
        # The reference point for a held part is the middle of its underside.
        # For a vertical bottle, the underside is the foot.
        # Place it exactly on the coaster top.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        dest_bottle.descent_speed = 0.01 # Slow descent to prevent toppling
        
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

