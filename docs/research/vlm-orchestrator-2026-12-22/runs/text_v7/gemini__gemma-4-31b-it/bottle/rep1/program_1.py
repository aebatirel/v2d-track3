from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand a bottle on a coaster.
    1. Remove the cube currently sitting on the coaster.
    2. Stand the lying bottle upright on the coaster, neck up.
    """
    
    # Phase 1: Perception
    # Identify the coaster, the cube (on the coaster), and the bottle (lying on the table).
    with step(r, 'look') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # There are two blocks: the cube and the bottle.
        # The cube is on the coaster; the bottle is the other block (and is a 'rod').
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Try to find them anyway, but if we don't have two blocks, something is wrong.
            # One might be seen as something else, but given the task, there should be two blocks.
            pass
            
        cube = sc.find('block', near=coaster.center)
        if cube is None:
            # Fallback: identify by size (cube is smaller than the bottle)
            if len(blocks) >= 2:
                cube = min(blocks, key=lambda b: b.length)
            else:
                return s.fail('perception')
                
        bottle = sc.find('block', exclude=[cube])
        if bottle is None:
            # Fallback: identify by size (bottle is the larger block)
            if len(blocks) >= 2:
                bottle = max(blocks, key=lambda b: b.length)
            else:
                return s.fail('perception')

    # Phase 2: Clear the Coaster
    # The cube must be off the coaster before the bottle can be placed there.
    with step(r, 'clear_cube') as s:
        # Find a free spot for the cube, ensuring we don't place it on the bottle.
        dest_cube = place_aside(r, cube, avoid=[bottle])
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Pick the cube and move it to the aside location.
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # Phase 3: Stand the Bottle
    # We need a fresh look to ensure positions are accurate after the arm has moved.
    with step(r, 'look_again') as s:
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # place_upright handles the geometry of pivoting a rod (the bottle) 
        # from lying on its side to standing on its end (the foot/wide end).
        # The 'base' is the coaster.
        dest_bottle = place_upright(coaster, bottle, foot='wide')
        
        # The place_upright helper returns a Place object that contains 
        # the necessary grasp and reorientation sequence.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

