from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off the coaster.
    
    Key observations from previous tests:
    - The coaster and cube may be seen as a single 'lid' part because the cube 
      acts as a knob on the coaster's plate.
    - The bottle may be seen as two 'block' parts (neck and body) because the 
      neck is narrower and the library splits parts that look like they are stacked.
    - To remove the cube, we can pick the 'lid' (coaster+cube). The library's 
      grasp for a lid focuses on the knob, so the robot will grab the cube and 
      pull it off the fixed coaster.
    """

    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        
        # The coaster+cube is often seen as a 'lid'. If not, we look for a 'disc'.
        coaster_cube = sc.find('lid')
        if coaster_cube is None:
            # Maybe it's already a disc and a separate block
            coaster_cube = sc.find('disc')
            
        # Find the bottle. It's likely the largest block in the scene.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
            
        if coaster_cube is None or bottle is None:
            return s.fail('perception')

    # 2. Clear the cube off the coaster
    with step(r, 'clear_cube') as s:
        # If it's a 'lid', picking it will target the knob (the cube).
        # Since the coaster is fixed, only the cube will be lifted.
        dest_cube = place_aside(r, coaster_cube)
        if dest_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, coaster_cube, dest_cube)
        if held_cube is None:
            # If coaster_cube was already a disc, the cube is a separate block.
            if coaster_cube.kind == 'disc':
                cube = sc.find('block', near=coaster_cube)
                if cube is None: return s.fail('perception')
                held_cube, why = pick_for(r, cube, dest_cube)
                if held_cube is None: return s.fail(why)
            else:
                return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle on the coaster
    # Re-perceive to get the cleaned coaster
    with step(r, 'look_coaster') as s:
        sc = see(r)
        coaster = sc.find('disc')
        bottle = sc.find('block', exclude=[coaster]) # Largest block
        if coaster is None or bottle is None:
            return s.fail('perception')
        
        bottle_len = bottle.length

    # Target: Bottle foot on the coaster. 
    # Reference point for a standing bottle is the center of the foot.
    dest_bottle = place_on(coaster, bottle, depth=0)
    
    with step(r, 'stand_bottle') as s:
        held, why = pick_for(r, bottle, dest_bottle)
        if held is None:
            return s.fail(why)
        
        # Stand the bottle up (tilt from 0 to pi/2 about the grip)
        res = reorient(r, held, math.pi/2, pivot='grip')
        if res:
            return s.fail(res)
            
        why = put(r, held, dest_bottle)
        if why:
            return s.fail(why)

    # 4. Verify orientation (neck-up vs neck-down)
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        bottle_now = sc.find('block', near=coaster)
        if bottle_now is None:
            return s.fail('perception')
        
        # Bottle body diameter: 2.6-3.2 cm. Neck diameter: 1.3-1.7 cm.
        # box.size[0] is the diameter of the top face for a round part.
        top_diameter = bottle_now.box.size[0]
        
        if top_diameter > 0.022: # It's the body (neck-down)
            s.note(orientation='neck_down', diameter=top_diameter)
            
            # Pick it up to flip it
            held, why = pick_for(r, bottle_now, dest_bottle)
            if held is None:
                return s.fail(why)
            
            # Flip strategy: rotate to horizontal, pitch by pi, rotate back to vertical.
            # 1. Lower to horizontal
            res = reorient(r, held, 0, pivot='grip')
            if res: return s.fail(res)
            
            # 2. Flip 180 degrees
            res = reorient(r, held, math.pi, pivot='grip')
            if res: return s.fail(res)
            
            # 3. Return to vertical
            res = reorient(r, held, math.pi/2, pivot='grip')
            if res: return s.fail(res)
            
            # Put it back
            why = put(r, held, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note(orientation='neck_up', diameter=top_diameter)

    return None


