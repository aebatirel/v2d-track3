from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright (neck up) on the coaster.
    
    Strategy:
    1. Identify the coaster (disc, lid, or round block).
    2. Identify the cube. If the coaster is seen as a 'lid', the cube is the knob.
    3. Remove the cube by picking it and placing it aside.
    4. Identify the bottle as the largest 'block'.
    5. Pick the bottle, lift it high to avoid reachability issues, reorient it to be vertical, and place it on the coaster.
    6. Verify orientation using the top diameter: if wide, it's neck-down.
    7. If neck-down, pick it up, flip it 180 degrees high, and place it again.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        
        # Coaster is usually a disc or lid.
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            # Fallback: look for a round block near the expected position (25cm from base)
            blocks = sc.all('block')
            if blocks:
                coaster = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array([0.25, 0])))
            else:
                return s.fail('perception')

        # Identify the cube. 
        # If the coaster is a 'lid', the cube is essentially the 'knob' of that lid.
        # Otherwise, look for a small block near the coaster.
        cube = None
        if coaster.kind == 'lid':
            cube = coaster # We will treat the lid as the part to pick to remove the knob
        else:
            blocks = sc.all('block')
            others = [b for b in blocks if b != coaster]
            if others:
                # Cube is the smallest block near the coaster
                cube = min(others, key=lambda b: (np.linalg.norm(np.array(b.center) - np.array(coaster.center)), b.length))
                if np.linalg.norm(np.array(cube.center) - np.array(coaster.center)) > 0.05:
                    cube = None

    # 2. Clear the cube off the coaster
    if cube is not None:
        with step(r, 'clear_cube') as s:
            dest_cube = place_aside(r, cube)
            if dest_cube is None:
                return s.fail('unreachable')
            
            # If the cube was the 'lid' (coaster+cube), picking for the lid 
            # will target the knob, lifting the cube off the fixed coaster.
            held_cube, why = pick_for(r, cube, dest_cube, at='mid')
            if held_cube is None:
                return s.fail(why)
                
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
    else:
        s.note('cube_not_found_or_already_clear')

    # 3. Stand the bottle on the coaster
    with step(r, 'look_bottle') as s:
        sc = see(r)
        
        # Re-identify coaster for current coordinates
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            blocks = sc.all('block')
            if blocks:
                coaster = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array([0.25, 0])))
            else:
                return s.fail('perception')

        # Bottle is the largest block.
        blocks = sc.all('block')
        # Exclude the coaster if it was identified as a block.
        candidates = [b for b in blocks if b != coaster]
        if not candidates:
            return s.fail('perception')
        bottle = max(candidates, key=lambda b: b.length)

    # Target placement: standing on the coaster.
    dest_bottle = place_on(coaster, bottle, depth=0)
    
    with step(r, 'stand_bottle') as s:
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # To avoid 'unreachable' during reorient, lift the part high first.
        r.lift(0.1)
        
        # Tilt 90 degrees to stand it up.
        res = reorient(r, held_bottle, math.pi/2, pivot='grip')
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # 4. Verify and correct orientation (neck-up vs neck-down)
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        # Identify the bottle now standing on the coaster.
        bottle_standing = sc_after.find('block', near=coaster)
        if bottle_standing is None:
            return s.fail('perception')
        
        # Body diameter: 2.6-3.2 cm. Neck diameter: 1.3-1.7 cm.
        # If the top face is wide, it's standing on its neck (neck-down).
        top_diameter = bottle_standing.box.size[0] if bottle_standing.box else bottle_standing.width
        
        if top_diameter > 0.022: 
            s.note(orientation='neck_down', diameter=top_diameter)
            
            # Flip the bottle to be neck-up.
            held_flip, why = pick_for(r, bottle_standing, dest_bottle)
            if held_flip is None:
                return s.fail(why)
            
            r.lift(0.1)
            res = reorient(r, held_flip, math.pi, pivot='grip')
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note(orientation='neck_up', diameter=top_diameter)

    return None

