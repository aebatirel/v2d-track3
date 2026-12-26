from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube currently sitting on the coaster.
    2. Stand the lying bottle upright on the coaster, neck up.
    """
    
    # Phase 1: Perception
    # Identify the coaster, the cube, and the bottle.
    with step(r, 'look') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # The bottle is a round part lying on its side, which the library identifies 
        # as a 'block' with a 'rod' record.
        blocks = sc.all('block')
        bottle = next((b for b in blocks if b.rod), None)
        
        # The cube is the block that is not the bottle. 
        # It is also typically the one sitting on the coaster.
        cube = next((b for b in blocks if b != bottle), None)
        
        # Fallback: if the rod detection failed, use size and position.
        if bottle is None or cube is None:
            if len(blocks) >= 2:
                # Bottle is significantly longer than the cube.
                sorted_blocks = sorted(blocks, key=lambda b: b.length)
                cube = sorted_blocks[0]
                bottle = sorted_blocks[-1]
            else:
                return s.fail('perception')

    # Phase 2: Clear the Coaster
    # The cube must be moved away to make room for the bottle.
    with step(r, 'clear_cube') as s:
        # Find a free spot for the cube, ensuring we don't place it on top of the bottle.
        dest_cube = place_aside(r, cube, avoid=[bottle])
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Pick the cube and place it aside.
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # Phase 3: Stand the Bottle
    # We look again to get the most current positions of the coaster and bottle.
    with step(r, 'look_again') as s:
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # place_upright stands a rod-like part on its end.
        # 'foot=wide' ensures it stands on the base of the bottle, not the neck.
        dest_bottle = place_upright(coaster, bottle, foot='wide')
        
        # Pick the bottle using a grasp that is compatible with the uprighting motion.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        # Put the bottle down in the upright position.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
