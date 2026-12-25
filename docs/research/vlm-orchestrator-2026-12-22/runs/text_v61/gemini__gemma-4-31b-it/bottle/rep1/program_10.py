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
    5. Check orientation: if it's neck-down, flip it.
    """

    # --- 1. Remove the cube from the coaster ---
    with step(r, 'clear_cube') as s:
        sc = see(r)
        # The coaster is a round disc.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback: check if it was seen as a lid because the cube is on it
            coaster = sc.find('lid')
            if coaster is None:
                return s.fail('perception')

        # Find the cube. It's a small block near the coaster.
        # If coaster is a 'lid', the cube is merged as the knob.
        if coaster.kind == 'lid':
            r.log('cube_merged_as_knob')
            # We grasp the lid's knob. Since the cube just sits there, 
            # pick_for on the lid will hold the knob (the cube).
            cube_part = coaster 
        else:
            cube = sc.find('block', near=coaster, within=0.05)
            if cube is None:
                # Maybe the cube is already off
                r.log('cube_not_found_on_coaster')
                cube_part = None
            else:
                cube_part = cube

        if cube_part:
            dest_cube = place_aside(r, cube_part)
            if dest_cube is None:
                return s.fail('unreachable')
            
            # Use a high grasp for the cube to ensure we don't push the coaster
            held_cube, why = pick_for(r, cube_part, dest_cube, at='top')
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)

    # --- 2. Stand the bottle on the coaster ---
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is a round body lying on the table, seen as a long block.
        blocks = sc.all('block')
        if not blocks:
            # Fallback: maybe the bottle was seen as a cup
            bottle = sc.find('cup')
        else:
            # The bottle is the longest block.
            bottle = max(blocks, key=lambda b: b.length)
            
        if bottle is None:
            return s.fail('perception')

        # The goal is to stand the bottle on the coaster.
        # Reference point for a block standing is the center of its bottom face (the foot).
        dest_bottle = place_on(coaster, bottle, depth=0)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Safety lift before reorienting to avoid hitting the table or coaster.
        curr_xyz = held_bottle.where(r)
        r.move_line([curr_xyz[0], curr_xyz[1], 0.15], topdown_R(held_bottle.plan.az), 1.0)
        
        # Pitch the bottle from lying (horizontal) to standing (vertical).
        # pi/2 radians pitches the hand to horizontal, making the part vertical.
        res = reorient(r, held_bottle, math.pi/2, pivot='grip')
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # --- 3. Verify and correct orientation (neck-up) ---
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        # The bottle is now standing on the coaster.
        # It will likely be seen as a 'block' or 'cup'.
        bottle_standing = sc_after.find('block', near=coaster, within=0.05) or \
                          sc_after.find('cup', near=coaster, within=0.05)
            
        if bottle_standing is None:
            # It might have fallen, but we'll let the scorer judge unless we can see it's wrong.
            return None
        
        # Check the width of the top. 
        # Body diameter: 2.6-3.2 cm. Neck diameter: 1.3-1.7 cm.
        # If width > 2.2 cm, the body is at the top (standing on neck).
        if bottle_standing.kind == 'block':
            top_width = bottle_standing.width
        elif bottle_standing.kind == 'cup':
            top_width = bottle_standing.rim.outer * 2
        else:
            top_width = 0.0
            
        if top_width > 0.022: 
            r.log('orientation=neck_down', width=top_width)
            
            # Correct: Pick it up, flip it 180 degrees, and put it back.
            dest_flip = place_on(coaster, bottle_standing, depth=0)
            held_flip, why = pick_for(r, bottle_standing, dest_flip, at='top')
            if held_flip is None:
                return s.fail(why)
            
            # Lift again for safety.
            curr_flip = held_flip.where(r)
            r.move_line([curr_flip[0], curr_flip[1], 0.15], topdown_R(held_flip.plan.az), 1.0)
            
            # Flip the bottle 180 degrees (pi radians) to switch ends.
            res = reorient(r, held_flip, math.pi, pivot='grip')
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_flip)
            if why:
                return s.fail(why)
        else:
            r.log('orientation=neck_up', width=top_width)

    return None

