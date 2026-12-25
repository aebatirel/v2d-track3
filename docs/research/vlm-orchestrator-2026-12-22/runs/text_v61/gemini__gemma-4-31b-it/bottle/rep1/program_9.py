from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster, neck up.
    1. Remove the cube from the coaster. (The cube may be seen as the knob of a 'lid' 
       if the coaster is seen as the lid's plate).
    2. Pick the bottle (lying on its side).
    3. Stand it upright using reorient and place it on the coaster.
    4. Verify orientation: if it's standing on its neck (top is wide), flip it.
    """

    # 1. Remove the cube from the coaster
    with step(r, 'clear_cube') as s:
        sc = see(r)
        # Coaster is a round disc; if the cube is on it, it may be seen as a 'lid'
        coaster = sc.find('lid') or sc.find('disc')
        if coaster is None:
            return s.fail('perception')

        # Case A: Cube is seen as a separate block
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is not None:
            dest_cube = place_aside(r, cube)
            if dest_cube is None:
                return s.fail('unreachable')
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
        
        # Case B: Cube is merged with coaster as the 'knob' of a 'lid'
        elif coaster.kind == 'lid':
            s.note('cube_merged_as_knob')
            # We use the v2 API to grasp the knob specifically
            knob_center = coaster.knob.center
            knob_top = coaster.knob.top
            # Cube width is 2.0-2.4 cm
            grasp = plan_grasp(r, knob_center, 0.022, knob_top, floor=coaster.knob.base_top)
            held_cube = pick(r, grasp)
            if held_cube is None:
                return s.fail('grasp_miss')
            
            dest_cube = place_aside(r, coaster)
            if dest_cube is None:
                return s.fail('unreachable')
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
        else:
            s.note('cube_not_found_already_off')

    # 2. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is the longest block lying on the table.
        blocks = sc.all('block')
        if not blocks:
            # Fallback: maybe the bottle is seen as a cup
            bottle = sc.find('cup')
        else:
            bottle = max(blocks, key=lambda b: b.length)
            
        if bottle is None:
            return s.fail('perception')

        # Goal: bottle foot centered on coaster top.
        dest_bottle = place_on(coaster, bottle, depth=0)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Lift high enough to reorient without hitting the table.
        # Bottle length is ~10cm, so 15cm is safe.
        curr_xyz = held_bottle.where(r)
        r.move_line([curr_xyz[0], curr_xyz[1], 0.15], topdown_R(held_bottle.plan.az), 1.0)
        
        # Pitch the bottle from lying (0 rad) to standing (pi/2 rad).
        # reorient(pi/2) makes the held part vertical.
        res = reorient(r, held_bottle, math.pi/2, pivot='grip')
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # 3. Verify orientation (neck-up vs neck-down)
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        # Bottle should be on the coaster.
        bottle_standing = sc_after.find('block', near=coaster, within=0.05) or \
                          sc_after.find('cup', near=coaster, within=0.05)
            
        if bottle_standing is None:
            return s.fail('perception')
        
        # Body diameter: 2.6-3.2 cm. Neck diameter: 1.3-1.7 cm.
        # If top width > 2.2 cm, it's standing on its neck (body is on top).
        top_width = bottle_standing.width if bottle_standing.kind == 'block' else bottle_standing.rim.outer * 2
        
        if top_width > 0.022: 
            s.note('orientation=neck_down', top_width=top_width)
            
            # Correct: Pick up, flip 180 deg, put back.
            dest_bottle = place_on(coaster, bottle_standing, depth=0)
            held_flip, why = pick_for(r, bottle_standing, dest_bottle)
            if held_flip is None:
                return s.fail(why)
            
            curr_flip = held_flip.where(r)
            r.move_line([curr_flip[0], curr_flip[1], 0.15], topdown_R(held_flip.plan.az), 1.0)
            
            # Flip bottle 180 degrees to make it neck-up.
            res = reorient(r, held_flip, math.pi, pivot='grip')
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note('orientation=neck_up', top_width=top_width)

    return None

