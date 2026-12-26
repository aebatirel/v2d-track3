from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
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
        # The bottle's reference point (when picked lying down) is its center.
        # To stand it up, the foot must be on the coaster.
        # The distance from the center to the foot is half the length.
        dist_to_foot = np.linalg.norm(bottle.rod.a - (bottle.rod.a + bottle.rod.b) / 2)
        
        # Target: the bottle's foot on the coaster.
        # Since the reference point is the center, we lift the target z by the dist to the foot.
        dest_bot = place_on(coaster, bottle)
        dest_bot.z = coaster.top + dist_to_foot
        
        # Pick the bottle. pick_for will plan a grasp compatible with the final place_on target.
        held_bot, why = pick_for(r, bottle, dest_bot)
        if held_bot is None:
            return s.fail(why)
        
        # Lift to ensure we have room to reorient.
        r.lift(0.05)
        
        # Determine the pitch angle to make the neck point up.
        # u is the vector from foot (a) to neck (b).
        u = bottle.rod.u
        r_vec = radial(bottle.center)
        
        # Based on API: positive angle turns the part's top towards the base.
        # If the neck points away (u @ r_vec > 0), a positive angle lifts the neck to vertical.
        angle = np.pi/2 if (u @ r_vec) > 0 else -np.pi/2
        
        # To avoid IK failures ('unreachable') during reorient, move the bottle 
        # closer to the base and higher up during the rotation.
        # Bottle center is at ~15-20cm; move to ~12cm.
        to_xy = bottle.center - 0.06 * r_vec
        to_pos = np.r_[to_xy, 0.15]
        
        # Reorient the bottle to be vertical.
        # pivot='grip' is stable; to=to_pos moves the bottle to a more reachable IK region.
        why = reorient(r, held_bot, angle, pivot='grip', to=to_pos, keep_above=0.05)
        if why:
            # If reorient fails, we try a slightly different 'to' position.
            to_pos_alt = np.r_[bottle.center - 0.03 * r_vec, 0.18]
            why = reorient(r, held_bot, angle, pivot='grip', to=to_pos_alt, keep_above=0.05)
            if why:
                return s.fail(why)
        
        # Now that the bottle is vertical, put it on the coaster.
        # The put function will handle the move from the 'to' position to the coaster.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

