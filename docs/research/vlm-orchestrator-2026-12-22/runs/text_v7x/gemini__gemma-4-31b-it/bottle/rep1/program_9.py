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
        
        # Ensure the bottle is identified as a rod to access its orientation.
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
        
        # Pick the bottle. Using the destination as the target for pick_for 
        # helps find a grasp that is compatible with the final upright pose.
        held_bot, why = pick_for(r, bottle, dest_bot)
        if held_bot is None:
            return s.fail(why)
        
        # To avoid the 'unreachable' errors from the previous attempts, 
        # we avoid moving too high (e.g., z=0.15 was too high).
        # We use a modest lift height that is still clear of the coaster.
        safe_z = 0.08
        current_pos = held_bot.where(r)
        r.move_line(np.r_[current_pos[:2], safe_z], held_bot.R(), T=1.0)
        
        # Determine the rotation needed to make the neck point up.
        # bottle.rod.u is the unit xy vector from the foot (a) to the neck (b).
        u = bottle.rod.u
        # Radial vector from base to bottle center.
        r_vec = radial(bottle.center)
        dot = u @ r_vec
        
        # Logic for reorient (pitching the wrist):
        # A positive angle turns the part's top (the side facing +z) towards the robot base.
        # If the neck is pointing away from the base (dot > 0), this rotation 
        # will lift the neck axis from horizontal to vertical (up).
        angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # Reorienting can be tricky with reachability. 
        # We move the pivot slightly towards the base using 'to' 
        # to keep the motion within the robot's reachable workspace.
        pivot_to = bottle.center - 0.03 * r_vec
        pivot_to_xyz = np.r_[pivot_to, safe_z]
        
        # keep_above ensures the bottom of the bottle does not hit the table.
        why = reorient(r, held_bot, angle, pivot='grip', to=pivot_to_xyz, keep_above=0.03)
        if why:
            # If the 'to' adjustment failed, try without it.
            why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.03)
            if why:
                return s.fail(why)
        
        # Finally, put the bottle on the coaster.
        # Since we reoriented it to be vertical, put() will lower it onto its foot.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

