from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Take a cube off a coaster, then stand a bottle upright on the coaster, neck up.
    
    Plan:
    1. Perceive the scene: find the coaster (disc), the bottle (block with rod record), 
       and the cube (block without rod record).
    2. Move the cube off the coaster using place_aside.
    3. Stand the bottle upright on the coaster using place_upright.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is a long round part lying on its side, which the API
        # classifies as a 'block' with a 'rod' record.
        # The cube is a small 'block' without a 'rod' record.
        blocks = sc.all('block')
        bottle = next((b for b in blocks if b.rod is not None), None)
        cube = next((b for b in blocks if b.rod is None), None)
        
        if bottle is None or cube is None:
            # Double check in case the cube was somehow seen as a rod or vice versa
            # Though based on dimensions, bottle is 7-8cm and cube is 2cm.
            return s.fail('perception')
        
        s.note(bottle_id=bottle.id, cube_id=cube.id, coaster_id=coaster.id)

    # Phase 2: Remove the cube from the coaster
    with step(r, 'remove_cube') as s:
        # Place the cube aside, avoiding the bottle's current position
        dest_cube = place_aside(r, cube, avoid=[bottle])
        if dest_cube is None:
            return s.fail('unreachable')
        
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_cube)
        if why:
            return s.fail(why)

    # Phase 3: Stand the bottle on the coaster
    # We look again to ensure the bottle hasn't moved (e.g., rolled) during the cube removal.
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        bottle = sc.get(bottle)
        coaster = sc.get(coaster)
        
        if bottle is None or coaster is None:
            return s.fail('perception')
        
        # place_upright stands a rod part on its end. 'wide' ensures it stands on the foot.
        dest_bottle = place_upright(coaster, bottle, foot='wide')
        
        held, why = pick_for(r, bottle, dest_bottle)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_bottle)
        if why:
            return s.fail(why)
            
    return None

