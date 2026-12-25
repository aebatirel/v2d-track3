from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright (neck up) on the coaster.
    
    Strategy:
    1. Identify the coaster (fixed disc) and the cube sitting on it.
    2. Move the cube off the coaster to a free spot.
    3. Identify the bottle (longest block) lying on the table.
    4. Pick the bottle and reorient it from lying to standing.
    5. Place the bottle on the coaster.
    6. Verify if it is neck-up or neck-down by checking the top diameter.
    7. If neck-down, pick it up, flip it 180 degrees, and place it back.
    """

    # 1. Initial Perception: Find Coaster and Cube
    with step(r, 'initial_look') as s:
        sc = see(r)
        
        # Coaster is a fixed round disc.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback: The coaster is expected at ~25cm from base.
            blocks = sc.all('block')
            if blocks:
                coaster = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array([0.25, 0])))
            else:
                return s.fail('perception')

        # Cube is a small block sitting on the coaster.
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None:
            # If coaster is seen as a lid (cube as knob), we handle it.
            if coaster.kind == 'lid':
                cube = coaster
            else:
                # Cube might be the smallest block if find('block', near=...) fails
                blocks = sc.all('block')
                others = [b for b in blocks if b != coaster]
                if others:
                    cube = min(others, key=lambda b: b.length)
                else:
                    # Cube might already be off or not seen
                    s.note('cube_not_found')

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
        # If we didn't find a cube, we continue; the scorer checks if it's off.
        pass

    # 3. Identify the bottle
    with step(r, 'look_bottle') as s:
        sc = see(r)
        # Update coaster reference
        coaster = sc.find('disc')
        if coaster is None:
            # Use previous coaster if not seen in this look, or look again
            blocks = sc.all('block')
            if blocks:
                coaster = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array([0.25, 0])))

        # Bottle is the largest block lying on the table (not the coaster).
        blocks = sc.all('block')
        candidates = [b for b in blocks if b != coaster]
        if not candidates:
            return s.fail('perception')
        bottle = max(candidates, key=lambda b: b.length)

    # 4. Stand the bottle on the coaster
    # Target placement: upright on the coaster.
    dest_bottle = place_on(coaster, bottle, depth=0)
    
    with step(r, 'stand_bottle') as s:
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # The bottle is lying on its side. We must reorient it to be vertical.
        # angle = pi/2 pitches the wrist to move the part's axis from horizontal to vertical.
        res = reorient(r, held_bottle, math.pi/2, pivot='grip')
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
            # Maybe it fell or shifted; check again.
            return s.fail('perception')
        
        # Diameter check: Body is 2.6-3.2 cm, Neck is 1.3-1.7 cm.
        # If the top face seen by camera is wide, it's standing on its neck (neck-down).
        top_diameter = bottle_standing.box.size[0] if bottle_standing.box else bottle_standing.width
        
        if top_diameter > 0.022: 
            s.note(orientation='neck_down', diameter=top_diameter)
            
            # Correct: Pick it up, flip it 180 degrees, and put it back.
            held_flip, why = pick_for(r, bottle_standing, dest_bottle)
            if held_flip is None:
                return s.fail(why)
            
            # Flip the bottle around its grip.
            res = reorient(r, held_flip, math.pi, pivot='grip')
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note(orientation='neck_up', diameter=top_diameter)

    return None

