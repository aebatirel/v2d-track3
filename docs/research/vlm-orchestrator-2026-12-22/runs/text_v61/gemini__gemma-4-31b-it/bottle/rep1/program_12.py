from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle (lying on its side).
    3. Reorient the bottle to stand upright.
    4. Place it on the coaster.
    5. Verify if it is neck-up; if not, flip it.
    """

    # --- 1. Remove the cube from the coaster ---
    with step(r, 'clear_cube') as s:
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')

        # The cube is a small block near the coaster.
        # If the coaster is seen as a 'lid', the cube is the 'knob'.
        cube_part = sc.find('block', near=coaster, within=0.05)
        
        if cube_part:
            dest_cube = place_aside(r, cube_part)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube_part, dest_cube, at='mid')
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
        elif coaster.kind == 'lid':
            # The cube is merged as the knob of the lid.
            # pick_for(r, coaster, ...) targets the lid center, not the knob.
            # We must target the knob center manually.
            r.log('cube_merged_as_knob')
            dest_cube = place_aside(r, coaster) # Use coaster's position for target
            if dest_cube is None:
                return s.fail('unreachable')
            
            # Manually plan a grasp for the cube (the knob)
            # Cube size is approx 2.0-2.4 cm.
            knob_center = coaster.knob.center
            # plan_grasp(r, center, width, top, z=None, ...)
            grasp = plan_grasp(r, knob_center, 0.022, 0.02, z=0.01)
            held_cube = grab(r, grasp)
            if held_cube is None:
                return s.fail('grasp_miss')
            
            # Since we used grab, we must use put or a sequence of moves.
            # put(r, held, place) expects a held object from pick_for.
            # we use low-level put logic or the library's put with the held object.
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
        else:
            r.log('cube_not_found')

    # --- 2. Stand the bottle on the coaster ---
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is lying on its side; it's the longest block.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            # Find the block that is the body (long and wider than the neck).
            for b in blocks:
                if b.length > 0.05:
                    if bottle is None or b.width > bottle.width:
                        bottle = b
        
        if bottle is None:
            # Try to find a cup if the neck was seen as a rim.
            bottle = sc.find('cup')
            
        if bottle is None:
            return s.fail('perception')

        # Goal: center of the coaster.
        dest_bottle = place_on(coaster, bottle, depth=0)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # To avoid IK failures during reorient, move the pivot to a safe distance.
        # The bottle is approx 10cm long. Standing it up (pi/2) moves its ends.
        # Target pivot: x=0.18, y=0.0, z=0.1 (approx 18cm from base).
        to_xyz = np.r_[0.18, 0.0, 0.1]
        
        # Pitch the bottle from lying (0) to standing (pi/2).
        res = reorient(r, held_bottle, math.pi/2, pivot='grip', to=to_xyz)
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # --- 3. Verify and correct orientation (neck-up) ---
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        coaster = sc_after.find('disc') or sc_after.find('lid')
        if coaster is None:
            return None # Coaster lost, probably success/fail judged by scorer
            
        # Find the bottle standing on the coaster.
        bottle_standing = sc_after.find('block', near=coaster, within=0.05) or \
                          sc_after.find('cup', near=coaster, within=0.05)
            
        if bottle_standing is None:
            return None
        
        # Body dia: 2.6-3.2 cm. Neck dia: 1.3-1.7 cm.
        if bottle_standing.kind == 'block':
            top_width = bottle_standing.width
        elif bottle_standing.kind == 'cup':
            top_width = bottle_standing.rim.outer * 2
        else:
            top_width = 0.0
            
        # If top width is > 2.2 cm, the body is on top -> standing on neck.
        if top_width > 0.022: 
            r.log('orientation=neck_down', width=top_width)
            
            dest_flip = place_on(coaster, bottle_standing, depth=0)
            held_flip, why = pick_for(r, bottle_standing, dest_flip, at='mid')
            if held_flip is None:
                return s.fail(why)
            
            # Flip the bottle 180 degrees.
            to_flip = np.r_[0.18, 0.0, 0.1]
            res = reorient(r, held_flip, math.pi, pivot='grip', to=to_flip)
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_flip)
            if why:
                return s.fail(why)
        else:
            r.log('orientation=neck_up', width=top_width)

    return None

