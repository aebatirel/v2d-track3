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
        
        # Ensure the bottle is indeed identified as a rod to access rod-specific data.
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
        # We want the bottle to stand on the coaster. 
        # The reference point of the bottle when standing is the center of its foot.
        dest_bot = place_on(coaster, bottle)
        
        # Pick the bottle using the destination to guide the grasp selection.
        # The library will search for a grasp that allows the part to be put at dest_bot.
        held_bot, why = pick_for(r, bottle, dest_bot)
        if held_bot is None:
            return s.fail(why)
        
        # Lift the bottle to a safe height to perform reorientation.
        # Using a height that is clearly above the coaster and the robot's base.
        lift_height = 0.15
        current_pos = held_bot.where(r)
        r.move_line(np.r_[current_pos[:2], lift_height], held_bot.R(), T=1.0)
        
        # Determine the rotation needed to make the neck point up.
        # bottle.rod.u is the unit xy vector from the foot (a) to the neck (b).
        u = bottle.rod.u
        # radial() gives the unit xy vector from the robot base to the part center.
        r_vec = radial(bottle.center)
        dot = u @ r_vec
        
        # Logic for reorient:
        # angle > 0 turns the part's top (the side currently facing up) towards the base.
        # If the neck is pointing away from the base (dot > 0), rotating the top 
        # towards the base (angle > 0) will rotate the neck axis from horizontal to vertical (up).
        # If the neck is pointing towards the base (dot < 0), rotating the top
        # away from the base (angle < 0) will rotate the neck axis to vertical (up).
        angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # We reorient around the grip to avoid hitting the table.
        # keep_above ensures the bottle does not touch the table during the pitch.
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            return s.fail(why)
        
        # Put the bottle on the coaster. 
        # Since we have reoriented the bottle to be vertical, 
        # put() will lower it onto the coaster's top.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

