from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle by its neck (to ensure the arm can reach the far coaster
       when the bottle is standing vertical).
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
        
        # Bottle is a block (specifically a 'rod'), lying on its side.
        bottle = sc.find('block', exclude=[cube])
        if bottle is None:
            return s.fail('perception')
        
        if bottle.rod is None:
            # Fallback: search all blocks for one that is a rod.
            for b in sc.all('block'):
                if b != cube and b.rod is not None:
                    bottle = b
                    break
            if bottle.rod is None:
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
        # Target: stand the bottle on the coaster.
        # Reference point of a vertical bottle is the middle of its foot.
        # place_on(base, part) puts the reference point (underside) at base.top.
        dest_bot = place_on(coaster, bottle)
        
        # Strategic Choice: Grasp the bottle by the neck.
        # This puts the TCP higher (z ~ 10cm), making it easier to reach the far coaster.
        neck_center = bottle.rod.b
        # Neck radius is bottle.rod.narrow.
        neck_width = 2 * bottle.rod.narrow
        axis_u = bottle.rod.u  # unit vector from foot (a) to neck (b)
        
        # Grasp azimuth: perpendicular to the bottle's axis.
        perp_az = np.r_[axis_u[1], -axis_u[0]]
        
        def find_neck_grasp(attempt):
            # Search for a grasp that can be picked and then placed vertically.
            # We don't need a complex check here as the neck grasp is generally robust.
            return plan_grasp(
                r, neck_center, neck_width, bottle.top, 
                z=bottle.top, ref=neck_center, 
                az=[perp_az, -perp_az], 
                first_ok=True
            )

        # Pick by the neck. Use track_max=None because the bottle hangs from the neck.
        held_bot, why = pick(r, find_neck_grasp, retries=1, track_max=None, check_before_lift=True)
        if held_bot is None:
            return s.fail(why)
        
        # Lift to clear the table.
        r.lift(0.05)
        
        # Determine reorientation angle to stand the bottle upright.
        # We hold the neck (b). We want the foot (a) to point down.
        # Current axis is u (a -> b). Vector from grip to foot is -u.
        # We want the vector from grip to foot to become [0, 0, -L].
        # Rotation is about the axis w = (-u) x [0, 0, -1] = u x [0, 0, 1].
        # Pitch axis of SO-101 is perpendicular to the vertical plane (base to TCP).
        tcp_xy = held_bot.where(r)[:2]
        pitch_axis = np.r_[tcp_xy[1], -tcp_xy[0], 0]
        rotation_axis = np.cross(axis_u, [0, 0, 1])
        
        # If rotation axis aligns with pitch axis, angle is positive.
        angle = np.pi/2 if np.dot(rotation_axis, pitch_axis) > 0 else -np.pi/2
        
        # Move to a comfort zone closer to the base to avoid IK limits during rotation.
        r_vec = radial(tcp_xy)
        to_pos = np.r_[tcp_xy - 0.05 * r_vec, 0.15]
        
        why = reorient(r, held_bot, angle, pivot='grip', to=to_pos, keep_above=0.05)
        if why:
            # Retry with slightly different position if the first fails.
            to_pos_alt = np.r_[tcp_xy - 0.03 * r_vec, 0.18]
            why = reorient(r, held_bot, angle, pivot='grip', to=to_pos_alt, keep_above=0.05)
            if why:
                return s.fail(why)
        
        # Place the vertical bottle on the coaster.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None


