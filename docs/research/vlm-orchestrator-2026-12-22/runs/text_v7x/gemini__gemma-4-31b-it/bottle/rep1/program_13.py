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
        # The bottle's reference point (for a 'block' or 'rod') is the middle of its volume.
        # To stand it on the coaster, the foot (bottom) must touch the coaster top.
        # The reference point's height will then be coaster.top + length/2.
        dest_bot = place_on(coaster, bottle)
        dest_bot.z = coaster.top + (bottle.length / 2)
        
        # Strategic Choice: Grasp the bottle by the neck.
        # The coaster is often at the limit of the arm's reach. If we grasp the middle,
        # the TCP is low (z ~ 6-8cm), which is harder to reach at 25cm.
        # Grasping the neck puts the TCP higher (z ~ 10-12cm), expanding the reach.
        
        neck_center = bottle.rod.b
        neck_width = 2 * bottle.rod.narrow_r
        axis_u = bottle.rod.u  # unit vector from foot (a) to neck (b)
        
        # Grasp azimuth: perpendicular to the bottle's axis.
        perp_az = np.r_[axis_u[1], -axis_u[0]]
        
        def find_neck_grasp(attempt):
            # We want a grasp that works for the pick and the final put.
            # The put is at dest_bot (vertical).
            def check_reach(plan):
                # Check pick pose
                q, off1, _ = r.ik(plan.tcp_for(neck_center)[0], plan.tcp_for(neck_center)[1], None)
                # Check put pose (bottle standing vertical)
                # The TCP will be roughly at the neck center + offset
                p_put = np.r_[dest_bot.xy, dest_bot.z + (bottle.length/2)]
                # Simplified check: can the arm reach the target xy at a reasonable height?
                q_put, off2, _ = r.ik(p_put, topdown_R(0), q)
                return (off1 < 0.01 and off2 < 0.01), 0, {}

            return plan_grasp(
                r, neck_center, neck_width, bottle.top, 
                z=neck_center[2], ref=neck_center, 
                az=[perp_az, -perp_az], check=check_reach
            )

        # Pick by the neck. Use track_max=None because the bottle hangs from the neck.
        held_bot, why = pick(r, find_neck_grasp, retries=1, track_max=None, check_before_lift=True)
        if held_bot is None:
            return s.fail(why)
        
        # Lift to clear the table and avoid collisions during reorientation.
        r.lift(0.05)
        
        # Determine reorientation angle.
        # Bottle axis is axis_u. We want axis_u to become [0, 0, 1].
        # We are grasping the neck, so we pivot about the grip.
        # r_vec is the radial vector from the base to the bottle.
        r_vec = radial(bottle.center)
        
        # If neck points away from base (u @ r_vec > 0), a positive angle 
        # (tilting top towards base) will bring the neck up?
        # Actually, the most reliable way is to use the sign of (u @ r_vec).
        # In SO-101, positive angle pitches the hand 'inward' (towards the base).
        # To make it stand upright, we pitch by 90 degrees.
        angle = np.pi/2 if (axis_u @ r_vec) > 0 else -np.pi/2
        
        # Move to a comfortable reorientation zone (closer to base, slightly higher)
        # to avoid IK limits at the far edge of the workspace.
        to_pos = np.r_[bottle.center - 0.05 * r_vec, 0.15]
        
        why = reorient(r, held_bot, angle, pivot='grip', to=to_pos, keep_above=0.05)
        if why:
            # Retry with a slightly different position if the first fails.
            to_pos_alt = np.r_[bottle.center - 0.03 * r_vec, 0.18]
            why = reorient(r, held_bot, angle, pivot='grip', to=to_pos_alt, keep_above=0.05)
            if why:
                return s.fail(why)
        
        # Place the vertical bottle on the coaster.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

