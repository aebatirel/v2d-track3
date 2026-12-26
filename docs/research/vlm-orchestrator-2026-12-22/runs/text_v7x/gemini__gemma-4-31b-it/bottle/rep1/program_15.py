from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle by its neck.
    3. Move the bottle so its axis is radial to the robot base.
    4. Reorient the bottle to be vertical (neck up).
    5. Place the bottle's foot on the coaster.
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
        
        # Bottle is a block (seen as a 'rod'), lying on its side.
        # We search for the block that has a rod record.
        bottle = None
        for b in sc.all('block'):
            if b != cube and b.rod is not None:
                bottle = b
                break
        
        if bottle is None:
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
        # Goal: bottle stands on its foot on the coaster.
        # Reference point: center of the bottle's foot underside.
        foot_xy = bottle.rod.a
        foot_xyz = np.r_[foot_xy, 0.0]
        
        # destination: the foot goes on the coaster.
        dest_bot = place_on(coaster, bottle)
        # Ensure the reference point for this destination is the foot.
        dest_bot.xy = coaster.center
        dest_bot.z = coaster.top
        
        # Neck parameters for grasping.
        neck_xy = bottle.rod.b
        # Height of the cylinder axis while lying is roughly bottle.top / 2.
        neck_xyz = np.r_[neck_xy, bottle.top / 2]
        # Neck width is 1.3-1.7 cm. Use 1.5 cm.
        neck_width = 0.015
        
        # Grasp azimuth: perpendicular to the bottle's axis u.
        u = bottle.rod.u
        perp_az = np.r_[u[1], -u[0]]
        
        def find_neck_grasp(attempt):
            # We grasp the neck and define the reference point as the foot.
            return plan_grasp(
                r, neck_xy, neck_width, bottle.top, 
                z=bottle.top / 2, ref=foot_xyz, 
                az=[perp_az, -perp_az], 
                first_ok=True
            )

        # Pick by the neck. Bottle hangs, so track_max=None.
        held_bot, why = pick(r, find_neck_grasp, retries=1, track_max=None, check_before_lift=True)
        if held_bot is None:
            return s.fail(why)
        
        # Lift to clear the table.
        r.lift(0.05)
        
        # Reorientation Strategy:
        # To make the bottle vertical using the robot's pitch (reorient), 
        # the bottle's axis u must be aligned with the arm's radial vector.
        # 1. Move the TCP to a position where the radial vector is parallel to u.
        # Since we hold the neck (b) and the foot (a) is at TCP - L*u,
        # if radial(to_pos) == u, then the foot is towards the base.
        
        to_pos_xy = bottle.center + u * 0.05
        # Ensure the target position is within a reasonable reach (15-25cm).
        dist = np.linalg.norm(to_pos_xy)
        if dist < 0.15:
            to_pos_xy = (to_pos_xy / dist) * 0.18
        elif dist > 0.25:
            to_pos_xy = (to_pos_xy / dist) * 0.22
            
        to_pos = np.r_[to_pos_xy, 0.15]
        
        # 2. Pitch the wrist to bring the foot down.
        # If radial(to_pos) == u, the foot is "inside" the TCP.
        # A negative angle (pitch up) in reorient moves the part's top 
        # (the neck/TCP) away from the base, thus bringing the foot down.
        # Check: angle > 0 turns the top towards the base. 
        # So if neck is at TCP and foot is at TCP - L*u, 
        # angle = -pi/2 should bring the foot to the table.
        
        # We use -pi/2 because we aligned radial(to_pos) with u.
        angle = -np.pi/2
        
        why = reorient(r, held_bot, angle, pivot='grip', to=to_pos, keep_above=0.02)
        if why:
            # If -pi/2 fails, the alignment might be opposite or reach is an issue.
            # Try a fallback angle or a different position.
            to_pos_alt = np.r_[bottle.center - u * 0.05, 0.15]
            why = reorient(r, held_bot, np.pi/2, pivot='grip', to=to_pos_alt, keep_above=0.02)
            if why:
                return s.fail(why)
        
        # Phase 4: Put the vertical bottle on the coaster.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

