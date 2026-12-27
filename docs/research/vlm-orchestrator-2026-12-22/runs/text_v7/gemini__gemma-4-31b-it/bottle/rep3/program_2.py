from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Stand the bottle upright on the coaster, neck up.
    
    The bottle is lying on its side (rod), and the coaster is a flat disc.
    A cube sits on the coaster and must be cleared first.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is a flat round disc.
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # The cube is a block sitting on the coaster.
        # We search for a block near the coaster's center.
        cube = sc.find('block', near=coaster.center)
        
        # The bottle is a long round part lying on its side. 
        # It is identified as a 'block' but has a '.rod' record.
        # We exclude the cube to find the bottle.
        bottle = sc.find('block', exclude=[cube])
        
        if bottle is None:
            return s.fail('perception')
        
        # place_upright requires the part to have a .rod record.
        if bottle.rod is None:
            # If the library failed to detect it as a rod, it might be a general block.
            # However, based on the task description, it should be a rod.
            r.log('warning', 'bottle does not have a rod record')

    # Phase 2: Clear the coaster
    if cube is not None:
        with step(r, 'clear_coaster') as s:
            # Find a free spot on the table to move the cube away.
            # We avoid the coaster to ensure the cube doesn't land back on it.
            dest_cube = place_aside(r, cube, avoid=[coaster])
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
    else:
        r.log('info', 'no cube found to remove')

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # place_upright is designed for long round parts lying on their side.
        # 'wide' foot ensures it stands on the base (the thicker end), not the neck.
        try:
            dest_bottle = place_upright(coaster, bottle, foot='wide')
        except ValueError as e:
            r.log('error', f'place_upright failed: {e}')
            return s.fail('perception')
        
        # pick_for searches for a grasp that is compatible with the stand-up motion.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # put executes the planned stand-up motion.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # Final check for logging purposes.
    # Note: After standing up, the bottle may be seen as a 'cup' or 'block'.
    with step(r, 'verify') as s:
        sc_final = see(r)
        # Check if any part is now on the coaster.
        found_on_coaster = False
        for p in sc_final.parts:
            if p.on == coaster.id or (p.on is not None and sc_final.get(p.on) == coaster):
                found_on_coaster = True
                break
        
        if not found_on_coaster:
            r.log('warning', 'bottle not detected on coaster in final look')

    return None

