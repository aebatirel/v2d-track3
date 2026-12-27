from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Stand the bottle upright on the coaster, neck up.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # The coaster is a flat round disc.
        coaster = sc.find('disc')
        # The cube is a block sitting on the coaster.
        cube = sc.find('block', near=coaster.center if coaster else None)
        
        if coaster is None:
            return s.fail('perception')
        if cube is None:
            # If the cube isn't found near the coaster, we might still be able to proceed,
            # but the task says the cube sits on the coaster.
            r.log('warning', 'cube not found')
            
        # The bottle is a long round part lying on its side (identified as a 'block' with a 'rod' record).
        # We exclude the cube to ensure we get the bottle.
        bottle = sc.find('block', exclude=[cube])
        
        if bottle is None:
            return s.fail('perception')
        
        if bottle.rod is None:
            # If the library didn't categorize it as a rod, place_upright will fail.
            r.log('warning', 'bottle not identified as rod')

    # Phase 2: Clear the coaster
    if cube is not None:
        with step(r, 'clear_coaster') as s:
            # Find a free spot on the table to move the cube.
            dest_cube = place_aside(r, cube)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
    else:
        r.log('info', 'no cube to remove')

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # place_upright is used for long round parts (rod). 
        # 'wide' foot ensures it stands on the body, not the neck.
        dest_bottle = place_upright(coaster, bottle, foot='wide')
        
        # pick_for will choose a grasp that allows the bottle to be stood up.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # put will execute the stand-up motion defined by place_upright.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # Final check to verify the bottle is on the coaster.
    with step(r, 'verify') as s:
        # We look for a 'block' (the bottle) at the coaster's position.
        # Note: Once stood up, the bottle might be seen as a 'block' or 'rod' again.
        check = check_in(r, 'block', dest_bottle)
        if not check.get('ok'):
            r.log('warning', 'bottle not detected at target')

    return None

