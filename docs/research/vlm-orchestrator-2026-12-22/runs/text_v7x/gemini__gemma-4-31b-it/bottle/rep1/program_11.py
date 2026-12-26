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
        # We exclude the cube and look for the largest remaining block.
        bottle = sc.find('block', exclude=[cube])
        if bottle is None:
            return s.fail('perception')
        
        # The bottle must be a 'rod' to get its axis (foot to neck).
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
        # Find a free spot on the table.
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
        # Target: the bottle's foot (reference point when standing) on the coaster.
        dest_bot = place_on(coaster, bottle)
        
        # Pick the bottle while it's lying on its side.
        # pick_for will plan a grasp that can reach the final place_on target.
        held_bot, why = pick_for(r, bottle, dest_bot)
        if held_bot is None:
            return s.fail(why)
        
        # To avoid collisions and ensure we have room to tilt, lift the bottle higher.
        r.lift(0.05)
        
        # Determine the pitch angle needed to make the neck point up.
        # bottle.rod.u is the unit xy vector from foot (a) to neck (b).
        u = bottle.rod.u
        # r_vec is the radial vector from the arm base to the bottle.
        r_vec = radial(bottle.center)
        
        # The SO-101 pitches the wrist about an axis perpendicular to the radial plane.
        # If the neck is pointing generally away from the base (u @ r_vec > 0),
        # a positive pitch (towards base) will lift the neck up.
        # If the neck is pointing towards the base (u @ r_vec < 0),
        # a negative pitch will lift the neck up.
        #- Note: Based on API, pi/2 is hand horizontal pointing AWAY from base.
        #- If neck is 'out', pitching 'away' (positive) rotates the axis to vertical.
        #- Actually, a rotation of pi/2 in the radial plane moves a horizontal vector 
        #   to vertical. The sign depends on the direction of the axis relative to the radial.
        angle = np.pi/2 if (u @ r_vec) > 0 else -np.pi/2
        
        # Reorient the bottle to be vertical.
        # Pivot is the grip to keep the motion simple.
        # keep_above ensures we don't clip the coaster or table.
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            return s.fail(why)
        
        # Finally, put the bottle on the coaster.
        # Because it's now vertical, the reference point (center of foot) is 
        # lowered onto the coaster's top surface.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None
