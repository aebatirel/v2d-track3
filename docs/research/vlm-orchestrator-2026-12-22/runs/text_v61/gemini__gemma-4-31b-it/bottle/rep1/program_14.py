from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle (lying on its side) and stand it up on the coaster.
    3. Ensure it is neck-up; if not, flip it.
    """

    def find_coaster(scene):
        """Helper to find the coaster regardless of its kind (disc, lid, or block)."""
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

        # The cube is typically a small block near the coaster.
        cube_part = sc.find('block', near=coaster, within=0.05)
        
        # If not found, check all blocks for something cube-sized near the coaster.
        if cube_part is None:
            all_blocks = sc.all('block')
            for b in all_blocks:
                if 0.015 < b.length < 0.03 and np.linalg.norm(np.array(b.center) - np.array(coaster.center)) < 0.05:
                    cube_part = b
                    break
        
        if cube_part:
            # Standard picking process for the cube.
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
            # The cube is merged as the knob of the lid (the coaster).
            r.log('cube_merged_as_knob')
            knob_center = coaster.knob.center
            # Create a manual grasp for the cube/knob. Use a narrow width to ensure a tight grip.
            grasp = plan_grasp(r, knob_center, 0.020, 0.02, z=0.01, close_s=0.5, track_max=None)
            held_cube = grab(r, grasp)
            if held_cube is None:
                return s.fail('grasp_miss')
            
            # Manual lift because grab() doesn't lift.
            r.lift(0.05)
            
            dest_cube = place_aside(r, coaster)
            if dest_cube is None:
                return s.fail('unreachable')
            
            # Use put with the grabbed part.
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
        else:
            r.log('cube_not_found_or_already_cleared')

    # --- 2. Stand the bottle on the coaster ---
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is the longest object in the scene.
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
        
        # Reorient the bottle from lying on its side to standing upright.
        # We use to=None to avoid IK errors by pivoting the wrist where it is.
        res = reorient(r, held_bottle, math.pi/2, pivot='grip', to=None)
        if res:
            return s.fail(res)
            
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    # --- 3. Verify and correct orientation (ensure neck is up) ---
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        coaster = find_coaster(sc_after)
        if coaster is None:
            return None 
            
        # Find the object now standing on the coaster.
        bottle_standing = sc_after.find('block', near=coaster, within=0.05) or \
                          sc_after.find('cup', near=coaster, within=0.05)
            
        if bottle_standing is None:
            return None
        
        # Determine if it's neck-up based on the top surface width.
        # Neck diameter: 1.3-1.7 cm; Body diameter: 2.6-3.2 cm.
        if bottle_standing.kind == 'block':
            top_width = bottle_standing.width
        elif bottle_standing.kind == 'cup':
            top_width = bottle_standing.rim.outer * 2
        else:
            top_width = 0.0
            
        # If the top width is > 2.2 cm, the body is on top -> bottle is standing on its neck.
        if top_width > 0.022: 
            r.log('orientation=neck_down', width=top_width)
            
            dest_flip = place_on(coaster, bottle_standing, depth=0)
            held_flip, why = pick_for(r, bottle_standing, dest_flip, at='mid')
            if held_flip is None:
                return s.fail(why)
            
            # Rotate 180 degrees to flip it.
            res = reorient(r, held_flip, math.pi, pivot='grip', to=None)
            if res: 
                return s.fail(res)
            
            why = put(r, held_flip, dest_flip)
            if why:
                return s.fail(why)
        else:
            r.log('orientation=neck_up', width=top_width)

    return None
