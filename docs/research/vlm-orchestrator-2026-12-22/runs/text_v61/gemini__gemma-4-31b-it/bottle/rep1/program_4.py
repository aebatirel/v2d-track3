from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright (neck up) on the coaster.
    
    Strategy:
    1. Identify the coaster (typically a 'disc', fallback to 'lid' or 'block').
    2. Identify the cube as a 'block' sitting on the coaster.
    3. Remove the cube by placing it aside.
    4. Identify the bottle as the remaining 'block' (the longest one).
    5. Pick the bottle, reorient it to be vertical, and place it on the coaster.
    6. Verify the orientation (neck-up vs neck-down) using the top diameter.
    7. If neck-down, pick it up, flip it 180 degrees, and place it again.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        
        # Coaster is a flat round disc.
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            # Fallback: look for a round block near the expected coaster position [0.25, 0]
            blocks = sc.all('block')
            if blocks:
                coaster = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array([0.25, 0])))
            else:
                return s.fail('perception')

        # Cube is a small block sitting on the coaster.
        cube = sc.find('block', near=coaster)
        # If the found block is the coaster itself, look for others.
        if cube == coaster:
            blocks = sc.all('block')
            others = [b for b in blocks if b != coaster]
            if others:
                cube = min(others, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(coaster.center)))
            else:
                cube = None

    # 2. Clear the cube off the coaster
    if cube is not None:
        with step(r, 'clear_cube') as s:
            dest_cube = place_aside(r, cube)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube, dest_cube, at='mid')
            if held_cube is None:
                return s.fail(why)
                
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
    else:
        # Cube not found; proceed as it might already be cleared or missed.
        pass

    # 3. Stand the bottle on the coaster
    with step(r, 'look_bottle') as s:
        sc = see(r)
        
        # Re-identify coaster to ensure current scene coordinates
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            blocks = sc.all('block')
            if blocks:
                coaster = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array([0.25, 0])))
            else:
                return s.fail('perception')

        # Find the bottle: the largest block that is not the coaster or the cube.
        # We use a list for exclude to avoid None entries.
        exclude_list = [p for p in [cube, coaster] if p is not None]
        bottle = sc.find('block', exclude=exclude_list)
        if bottle is None:
            blocks = sc.all('block')
            candidates = [b for b in blocks if b not in exclude_list]
            if candidates:
                bottle = max(candidates, key=lambda b: b.length)
            else:
                return s.fail('perception')

    # The goal is to stand the bottle on the coaster.
    # place_on centers the part's reference point on the coaster.
    dest_bottle = place_on(coaster, bottle, depth=0)
    
    with step(r, 'stand_bottle') as s:
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # The bottle is lying on its side. To stand it up, tilt it by 90 degrees.
        # pivot='grip' rotates the part around the TCP.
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
        
        # Bottle body diameter: 2.6-3.2 cm. Neck diameter: 1.3-1.7 cm.
        # If standing on its foot (neck-up), the top face is the narrow neck.
        # If standing on its neck (neck-down), the top face is the wide body.
        if bottle_standing.box:
            top_diameter = bottle_standing.box.size[0]
        else:
            # Fallback to general width if box is not available.
            top_diameter = bottle_standing.width
        
        # If top diameter is > 2.2 cm, it is standing on its neck (neck-down).
        if top_diameter > 0.022: 
            s.note(orientation='neck_down', diameter=top_diameter)
            
            # Pick it up again to flip it.
            held_flip, why = pick_for(r, bottle_standing, dest_bottle)
            if held_flip is None:
                return s.fail(why)
            
            # To flip a vertical bottle, rotate it 180 degrees around the pitch axis.
            res = reorient(r, held_flip, math.pi, pivot='grip')
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note(orientation='neck_up', diameter=top_diameter)

    return None
