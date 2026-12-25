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

    def find_coaster(scene):
        """Helper to find the coaster regardless of whether it's seen as disc, lid, or block."""
        c = scene.find('disc') or scene.find('lid')
        if c is None:
            blocks = scene.all('block')
            for b in blocks:
                if b.box.shape == 'round' and 0.05 < b.length < 0.07:
                    c = b
                    break
        return c

    # --- 1. Remove the cube from the coaster ---
    with step(r, 'clear_cube') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        if coaster is None:
            return s.fail('perception')

        # The cube is a small block near the coaster.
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
        elif coaster.kind == 'lid' and coaster.knob:
            # The cube is merged as the knob of the lid.
            r.log('cube_merged_as_knob')
            knob_center = coaster.knob.center
            # Cube is approx 2.0-2.4 cm.
            grasp = plan_grasp(r, knob_center, 0.022, 0.02, z=0.01)
            held_cube = grab(r, grasp)
            if held_cube is None:
                return s.fail('grasp_miss')
            
            dest_cube = place_aside(r, coaster)
            if dest_cube is None:
                return s.fail('unreachable')
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
        else:
            r.log('cube_not_found')

    # --- 2. Stand the bottle on the coaster ---
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is the longest block in the scene (excluding the coaster).
        blocks = sc.all('block')
        sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
        bottle = None
        for b in sorted_blocks:
            if b == coaster:
                continue
            if b.length > 0.06:
                bottle = b
                break
        
        if bottle is None:
            # Fallback to cup if the neck was seen as a rim.
            bottle = sc.find('cup')
            
        if bottle is None:
            return s.fail('perception')

        # Goal: center of the coaster.
        dest_bottle = place_on(coaster, bottle, depth=0)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Pivot at the grip and stay at the current target to avoid IK issues.
        to_xyz = held_bottle.plan.info['target']
        res = reorient(r, held_bottle, math.pi/2, pivot='grip', to=to_xyz)
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # --- 3. Verify and correct orientation (neck-up) ---
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        coaster = find_coaster(sc_after)
        if coaster is None:
            return None 
            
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
            
        # If top width > 2.2 cm, the body is on top -> standing on neck.
        if top_width > 0.022: 
            r.log('orientation=neck_down', width=top_width)
            
            dest_flip = place_on(coaster, bottle_standing, depth=0)
            held_flip, why = pick_for(r, bottle_standing, dest_flip, at='mid')
            if held_flip is None:
                return s.fail(why)
            
            to_flip = held_flip.plan.info['target']
            res = reorient(r, held_flip, math.pi, pivot='grip', to=to_flip)
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_flip)
            if why:
                return s.fail(why)
        else:
            r.log('orientation=neck_up', width=top_width)

    return None

