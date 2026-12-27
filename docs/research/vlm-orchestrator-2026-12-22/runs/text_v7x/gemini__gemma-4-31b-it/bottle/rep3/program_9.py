from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Move the bottle to a stable position, align it, and stand it up.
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
        # The bottle has 'rod' properties (end_a, end_b).
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # Confirm the bottle is the one with the rod measurement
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
    # Use a generic place at its center to plan a top-down grasp across its short side.
    pick_target = place_at(bottle.center, z=0.0)
    with step(r, 'pick_bottle') as s:
        held_bottle, why = pick_for(r, bottle, pick_target)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Verticalize the bottle
    with step(r, 'verticalize') as s:
        # 1. Define the robot's radial direction to the bottle
        phi_arm = np.arctan2(bottle.center[1], bottle.center[0])
        radial_vec = np.r_[np.cos(phi_arm), np.sin(phi_arm)]
        
        # 2. Move the held bottle to a "sweet spot" (15-18 cm) and lift it high (15 cm)
        # to ensure the swing during reorient does not hit the table or exceed joint limits.
        reorient_xy = 0.16 * radial_vec
        target_p = np.r_[reorient_xy, 0.15]
        
        # We use held_bottle.tcp_for to find the hand pose that places the bottle's 
        # reference point at our desired target_p.
        tcp_p, tcp_R = held_bottle.tcp_for(target_p, phi_arm)
        ok, off = r.move_line(tcp_p, tcp_R, T=2.0)
        if not ok:
            s.note(move_line_failed=True)

        # 3. Align the bottle so the neck (end_b) points away from the robot base.
        # This ensures that a positive pitch (rotating the top of the part towards the base)
        # will lift the neck up and bring the foot down.
        u_neck = (bottle.rod.b - bottle.rod.a) / bottle.length
        phi_neck = np.arctan2(u_neck[1], u_neck[0])
        turn_angle = phi_arm - phi_neck
        
        current_p, current_R = r.tcp(), held_bottle.R()
        # Rotate TCP about Z to align bottle axis with the radial vector.
        target_R_rot = rot([0, 0, 1], turn_angle) @ current_R
        ok_rot, off_rot = r.move_line(current_p, target_R_rot, T=1.0)
        if not ok_rot:
            s.note(rotation_failed=True)

        # 4. Pitch the wrist 90 degrees to stand the bottle upright.
        # Using pivot='grip' rotates the bottle around the TCP.
        # Positive angle moves the far end (neck) up and the near end (foot) down.
        res = reorient(r, held_bottle, angle=np.pi / 2, pivot='grip')
        if res:
            return s.fail(res)

    # Phase 5: Place the vertical bottle on the coaster
    with step(r, 'put_on_coaster') as s:
        # The bottle is now vertical. The reference point (underside middle) 
        # should go to the coaster's top.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Ensure a very slow, precise descent to avoid tipping the bottle.
        dest_bottle.descent_speed = 0.01
        
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
