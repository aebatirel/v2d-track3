from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Align the bottle axis to be radial.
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
        
        # Bottle is a block, lying on its side. It's the larger block.
        bottle = sc.find('block', exclude=[cube])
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
        # Calculate the radial azimuth of the bottle's position.
        phi_bot = np.arctan2(bottle.center[1], bottle.center[0])
        
        # We define a Place on the coaster with the bottle's axis aligned radially.
        # pick_for will then search for a grasp that allows this final alignment.
        dest_bot = place_on(coaster, bottle, orient=('axis', phi_bot))
        
        # Pick the bottle using the destination to guide the grasp selection.
        held_bot, why = pick_for(r, bottle, dest_bot)
        if held_bot is None:
            return s.fail(why)
        
        # To reorient without hitting the table or failing IK, we must lift the bottle high.
        # We move to a safe height (e.g., 15 cm) while keeping the current orientation.
        lift_height = 0.15
        current_pos = held_bot.where(r)
        r.move_line(np.r_[current_pos[:2], lift_height], held_bot.R(), T=1.0)
        
        # Determine the rotation needed to make the neck point up.
        # The bottle's long axis is stored in its 'rod' data (end_a is foot, end_b is neck).
        # We use the original bottle object to get the axis u = (end_b - end_a).
        # Since the API might not provide a '.rod' object but rather 'end_a' and 'end_b':
        u = np.array(bottle.end_b) - np.array(bottle.end_a)
        u = u / np.linalg.norm(u)
        
        r_vec = radial(bottle.center)
        dot = u @ r_vec
        
        # reorient angle > 0 turns the part's top towards the base.
        # If neck is 'in' (dot < 0), tilting towards base (angle > 0) brings the neck up.
        # If neck is 'out' (dot > 0), tilting away from base (angle < 0) brings the neck up.
        angle = np.pi/2 if dot < 0 else -np.pi/2
        
        # Pivot around the grip and move the pivot slightly higher to avoid collision.
        # We use the TCP's current xy and the lift_height.
        to_point = np.r_[held_bot.where(r)[:2], lift_height]
        why = reorient(r, held_bot, angle, pivot='grip', to=to_point, keep_above=0.05)
        if why:
            return s.fail(why)
        
        # Put the bottle on the coaster. 
        # The orient=('axis', phi_bot) in dest_bot handles the vertical axis alignment.
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None
