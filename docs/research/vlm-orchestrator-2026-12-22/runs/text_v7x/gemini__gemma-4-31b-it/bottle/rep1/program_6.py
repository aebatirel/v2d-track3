from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle (lying on its side).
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
        
        # Bottle is a block with rod information, lying on its side.
        # Find the block that is not the cube and has rod properties.
        bottle = None
        for p in sc.all('block', exclude=[cube]):
            if p.rod is not None:
                bottle = p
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
        # We use a simple place for the pick to ensure we can manipulate the part.
        # A target at its current center is usually reachable.
        pick_place = place_at(bottle.center)
        
        held_bot, why = pick_for(r, bottle, pick_place)
        if held_bot is None:
            return s.fail(why)
        
        # To use wrist pitch (reorient) to stand the bottle up, 
        # the bottle's long axis must be aligned with the radial plane.
        phi_bot = np.arctan2(bottle.center[1], bottle.center[0])
        
        try:
            # Align the held bottle's axis with the radial vector from the base.
            turn_to(held_bot, 'axis', phi_bot)
        except Exception as e:
            r.log('turn_failed', err=str(e))
            # If turn_to fails, we might still be able to reorient if the bottle was already radial.

        # Calculate the reorient angle to make the neck point up.
        # rod.u is the unit vector from foot (a) to neck (b).
        u = bottle.rod.u
        r_vec = radial(bottle.center)
        dot = u @ r_vec
        
        # dot > 0: neck is further from base than foot (out).
        # dot < 0: neck is closer to base than foot (in).
        # reorient angle > 0 turns the part's top towards the base.
        # If neck is 'out', tilting the wrist 'away' (angle < 0) brings the neck up.
        # If neck is 'in', tilting the wrist 'towards' (angle > 0) brings the neck up.
        angle = np.pi/2 if dot < 0 else -np.pi/2
        
        # Reorient the bottle to be vertical.
        # We use pivot='grip' to rotate around the TCP.
        # keep_above=0.05 ensures the bottle doesn't hit the table during the turn.
        why = reorient(r, held_bot, angle, pivot='grip', keep_above=0.05)
        if why:
            return s.fail(why)
        
        # Final destination: the bottle standing on the coaster.
        # place_on targets the center of the coaster's top.
        dest_bot = place_on(coaster, bottle)
        
        why = put(r, held_bot, dest_bot)
        if why:
            return s.fail(why)

    return None

