from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: stand the bottle on the coaster.
    1. Clear the cube off the coaster.
    2. Pick up the bottle (lying on its side).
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
        # Exclude the cube to ensure we find the bottle.
        bottle = sc.find('block', exclude=[cube])
        if bottle is None or bottle.rod is None:
            # If not seen as a rod, the robot might still see it as a block.
            # But we need the rod axis to stand it up.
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

    # Phase 2: Stand the bottle on the coaster.
    with step(r, 'stand_bottle') as s:
        # To stand it up, we first need to pick it. 
        # Since the target is vertical and the start is horizontal, 
        # we pick it first then reorient it.
        temp_place = place_aside(r, bottle)
        if temp_place is None:
            return s.fail('unreachable')
        
        held_bot, why = pick_for(r, bottle, temp_place)
        if held_bot is None:
            return s.fail(why)
        
        # Use the rod information to identify the foot and the axis.
        # rod.a is the foot, rod.b is the neck.
        foot_xy = bottle.rod.a
        neck_xy = bottle.rod.b
        u = bottle.rod.u  # unit vector from foot to neck
        
        # Determine the rotation angle to lift the neck.
        # reorient angle: > 0 turns the part's top towards the base.
        # Calculate radial vector from base to foot.
        v_base_to_foot = foot_xy / np.linalg.norm(foot_xy)
        dot = u @ v_base_to_foot
        
        # If dot > 0, neck is further from the base than the foot. 
        # Rotating "towards the base" (angle > 0) will lift the neck.
        # If dot < 0, neck is closer. Rotating "away from the base" (angle < 0) will lift it.
        angle = np.pi / 2 if dot > 0 else -np.pi / 2
        
        # The pivot is the foot of the bottle.
        pivot_start = np.r_[foot_xy, 0.0]
        # We want to move the foot to the coaster center, slightly above the table to avoid collisions.
        pivot_target = np.r_[coaster.center, coaster.top + 0.02]
        
        # Reorient the bottle: move pivot and tilt.
        why = reorient(r, held_bot, angle, pivot=pivot_start, to=pivot_target)
        if why:
            return s.fail(why)
        
        # Now the bottle is vertical, and the foot is at z = coaster.top + 0.02.
        # Lower it to the coaster surface.
        # We calculate the required TCP movement. Since the bottle is now vertical, 
        # we just move the hand straight down.
        current_tcp = r.tcp()
        target_tcp = current_tcp - np.array([0, 0, 0.02])
        
        ok, off = r.move_line(target_tcp, T=1.0)
        if not ok:
            s.note(move_line_failed=True)
        
        # Release the bottle.
        # Since we are not using a 'Place' object here, we manually let go.
        # we want to open the jaws and rise up.
        r.open(held_bot.plan.gap_open)
        r.lift(0.05)
        r.home()

    return None

