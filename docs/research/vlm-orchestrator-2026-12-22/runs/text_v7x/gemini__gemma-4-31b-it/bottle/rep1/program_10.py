from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Move it to a safe reachable area.
    4. Reorient the bottle to be vertical (neck up).
    5. Place the bottle on the coaster.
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
        # Exclude the cube to avoid picking it.
        bottle = sc.find('block', exclude=[cube])
        if bottle is None:
            return s.fail('perception')
        
        # Ensure the bottle is identified as a rod to access its orientation.
        if bottle.rod is None:
            # Fallback: check if any other block is a rod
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
        # Destination: bottle foot on the coaster's top.
        # place_on puts the part's reference point (underside) on the base's top.
        dest_bot = place_on(coaster, bottle)
        
        # Pick the bottle.
        held_bot, why = pick_for(r, bottle, dest_bot)
        if held_bot is None:
            return s.fail(why)
        
        # Move to a safe, reachable "sweet spot" before reorienting.
        # The SO-101 arm is most flexible at a radius of ~20-25cm.
        r_vec = radial(bottle.center)
        safe_xy = 0.22 * r_vec
        safe_z = 0.12
        safe_pos = np.r_[safe_xy, safe_z]
        
        # Move the held bottle to the safe position.
        # We use move_line to avoid colliding with other objects.
        r.move_line(safe_pos, held_bot.R(), T=1.0)
        
        # Determine the rotation needed to make the neck point up.
        # bottle.rod.u is the unit xy vector from the foot (a) to the neck (b).
        u = bottle.rod.u
        dot = u @ r_vec
        
        # Rotation Logic:
        # The robot pitches the hand about an axis perpendicular to the radial vector.
        # If the neck is pointing away from the base (dot > 0), a positive pitch 
        # (turning the top towards the base) will lift the neck up.
        # If the neck is pointing towards the base (dot < 0), a negative pitch 
        # will lift the neck up.
        angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # Reorient the bottle. 
        # We use pivot='grip' to rotate about the center of the grasp.
        # keep_above=0.05 ensures the bottle doesn't hit the table during the arc.
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            # If it fails at r=0.22, try r=0.20 as a fallback.
            r.move_line(0.20 * r_vec + np.r_[0,0,safe_z], held_bot.R(), T=1.0)
            why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
            if why:
                return s.fail(why)
        
        # Finally, put the bottle on the coaster.
        # Since it is now vertical, put() will lower it onto its foot.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

