from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster, neck up.
    1. Remove a cube from the coaster.
    2. Pick the bottle (lying on its side).
    3. Stand it upright using reorient.
    4. Place it on the coaster.
    5. Verify if it's neck-up; flip it if it's neck-down.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        
        # Coaster is a flat round disc.
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')

        # The cube is the block sitting on the coaster.
        cube = sc.find('block', near=coaster, within=0.05)
        
        # The bottle is the other block (usually the longest one).
        blocks = sc.all('block')
        bottle = None
        if blocks:
            # Exclude the cube to find the bottle.
            bottle_candidates = [b for b in blocks if b != cube]
            if bottle_candidates:
                bottle = max(bottle_candidates, key=lambda b: b.length)
        
        if bottle is None:
            # Fallback: maybe the bottle is seen as a 'cup' if it's open.
            bottle = sc.find('cup')
            if bottle is None:
                return s.fail('perception')

    # 2. Clear the cube off the coaster
    if cube is not None:
        with step(r, 'clear_cube') as s:
            dest_cube = place_aside(r, cube)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
                
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
    else:
        r.log('cube_not_found_already_off')

    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # Refresh scene to get current positions.
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # Refresh bottle reference.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
        if bottle is None:
            bottle = sc.find('cup')
        
        if bottle is None:
            return s.fail('perception')

        # Target: bottle foot on coaster center.
        dest_bottle = place_on(coaster, bottle, depth=0)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Lift the bottle significantly to avoid hitting the table during reorient.
        # The bottle length is ~8cm, so we need the TCP to be high.
        curr_xyz = held_bottle.where(r)
        safe_xyz = [curr_xyz[0], curr_xyz[1], 0.12]
        r.move_line(safe_xyz, topdown_R(held_bottle.plan.az), 1.0)
        
        # Pitch the bottle from lying (horizontal) to standing (vertical).
        # angle=pi/2 makes the hand horizontal, which makes the held bottle vertical.
        res = reorient(r, held_bottle, math.pi/2, pivot='grip')
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # 4. Verify orientation (neck-up vs neck-down)
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        # Bottle should now be a block standing on the coaster.
        bottle_standing = sc_after.find('block', near=coaster, within=0.05)
        if bottle_standing is None:
            # If it's not seen as a block, try cup.
            bottle_standing = sc_after.find('cup', near=coaster, within=0.05)
            
        if bottle_standing is None:
            return s.fail('perception')
        
        # Neck diameter: 1.3-1.7 cm. Body diameter: 2.6-3.2 cm.
        # In 'block', width is the full width of the top face.
        top_width = bottle_standing.width if bottle_standing.kind == 'block' else bottle_standing.rim.outer * 2
        
        # If the top face is wide (> 2.2 cm), it's standing on its neck (body is on top).
        if top_width > 0.022: 
            s.note('orientation=neck_down', top_width=top_width)
            
            # Correct: Pick it up, flip it 180 degrees (pi), and put it back.
            dest_bottle = place_on(coaster, bottle_standing, depth=0)
            held_flip, why = pick_for(r, bottle_standing, dest_bottle)
            if held_flip is None:
                return s.fail(why)
            
            # Lift to safe height before flip.
            curr_flip = held_flip.where(r)
            r.move_line([curr_flip[0], curr_flip[1], 0.12], topdown_R(held_flip.plan.az), 1.0)
            
            # Flip the bottle 180 degrees.
            res = reorient(r, held_flip, math.pi, pivot='grip')
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note('orientation=neck_up', top_width=top_width)

    return None

