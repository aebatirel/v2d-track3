from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright (neck up) on the coaster.
    
    Strategy:
    1. Identify the coaster (disc or lid) and the cube sitting on it.
    2. Move the cube off the coaster to a free spot.
    3. Identify the bottle (the longest block).
    4. Pick the bottle and reorient it to stand upright.
    5. To avoid IK issues (unreachable), the reorient pivot is moved higher and closer to the base.
    6. Place the bottle on the coaster.
    7. Verify orientation (neck-up vs neck-down) and flip if necessary.
    """

    # 1. Initial Perception: Find Coaster and Cube
    with step(r, 'initial_look') as s:
        sc = see(r)
        
        # Coaster can be a 'disc' or a 'lid' (if the cube is seen as a knob).
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        
        if coaster is None:
            return s.fail('perception')

        # The bottle is the largest block in the scene.
        blocks = sc.all('block')
        bottle = None
        cube = None
        if blocks:
            # Use the largest block as the bottle.
            bottle = max(blocks, key=lambda b: b.length)
            # The cube is the block that is not the bottle and is nearest to the coaster.
            cube_candidates = [b for b in blocks if b != bottle]
            if cube_candidates:
                cube = min(cube_candidates, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(coaster.center)))
            else:
                # If only one block is found and it's the bottle, the cube might be the knob of the 'lid'.
                # In that case, we can't pick the cube as a separate part easily.
                # But usually, it's seen as a block.
                cube = None
        else:
            return s.fail('perception')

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
        s.note('cube_not_found_or_already_off')

    # 3. Identify the bottle again in a fresh look
    with step(r, 'look_bottle') as s:
        sc = see(r)
        # Refresh coaster reference.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)

    # 4. Stand the bottle on the coaster
    # Target placement: upright on the coaster.
    dest_bottle = place_on(coaster, bottle, depth=0)
    
    with step(r, 'stand_bottle') as s:
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Lift the bottle higher before reorienting to avoid IK limits at the table.
        r.lift(0.05)
        
        # Move the pivot point during reorient to be higher and closer to the base.
        # This prevents 'unreachable' errors by keeping the motion in a more capable part of the workspace.
        tcp = r.tcp()
        # Move the turn target closer to base (0.8 factor) and higher (0.15m).
        to_pos = [tcp[0] * 0.8, tcp[1] * 0.8, 0.15]
        
        # Pitch the bottle from horizontal to vertical.
        res = reorient(r, held_bottle, math.pi/2, pivot='grip', to=to_pos)
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # 5. Verify and correct orientation (neck-up vs neck-down)
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        # Identify the bottle now standing on the coaster.
        bottle_standing = sc_after.find('block', near=coaster, within=0.05)
        if bottle_standing is None:
            # If it fell or shifted, we fail on perception.
            return s.fail('perception')
        
        # Check the diameter of the top face seen by the camera.
        # Body: 2.6-3.2 cm, Neck: 1.3-1.7 cm.
        top_diameter = bottle_standing.box.size[0] if bottle_standing.box else bottle_standing.width
        
        # If the top face is wide (> 2.2cm), it's standing on its neck (neck-down).
        if top_diameter > 0.022: 
            s.note(orientation='neck_down', diameter=top_diameter)
            
            # Correct: Pick it up, flip it 180 degrees (pi), and put it back.
            held_flip, why = pick_for(r, bottle_standing, dest_bottle)
            if held_flip is None:
                return s.fail(why)
            
            # Ensure it's lifted before flipping.
            r.lift(0.05)
            
            # Flip the bottle. Use a similar safer pivot.
            tcp_flip = r.tcp()
            to_flip = [tcp_flip[0] * 0.8, tcp_flip[1] * 0.8, 0.15]
            res = reorient(r, held_flip, math.pi, pivot='grip', to=to_flip)
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note(orientation='neck_up', diameter=top_diameter)

    return None


