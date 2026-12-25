from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off the coaster.
    """
    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        coaster = sc.find('disc')
        # Cube is sitting on the coaster
        cube = sc.find('block', near=coaster)
        # Bottle is lying on its side on the table
        bottle = sc.find('block', exclude=[cube])
        
        if coaster is None or cube is None or bottle is None:
            return s.fail('perception')

    # 2. Clear the cube off the coaster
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

    # 3. Stand the bottle on the coaster
    # Strategy: 
    # - Pick the bottle and tilt it to vertical (about its center).
    # - Put it on the coaster using depth=L/2 so the foot touches the coaster.
    # - Use see(r) to check if the top is the neck or the body.
    # - If it's neck-down, flip it and put it back.
    
    bottle_len = bottle.length
    coaster_center = coaster.center
    coaster_top = coaster.top
    
    def stand_bottle(target_bottle):
        # a) Pick the bottle for a place on the coaster
        # Using place_on with depth=L/2 targets the foot.
        dest_bottle = place_on(coaster, target_bottle, depth=bottle_len/2)
        
        held, why = pick_for(r, target_bottle, dest_bottle)
        if held is None:
            return held, why
        
        # b) Stand it up (tilt 90 deg about the grip)
        # Reorient should be done before the final put for high-precision placement.
        # we perform reorient while held and then put it.
        res = reorient(r, held, math.pi/2, pivot='grip')
        if res:
            return None, res
            
        # c) Put it on the coaster
        why = put(r, held, dest_bottle)
        if why:
            return None, why
        
        return True, None

    with step(r, 'stand_bottle_1') as s:
        success, why = stand_bottle(bottle)
        if not success:
            return s.fail(why)

    # 4. Check if it's neck-up or neck-down
    with step(r, 'verify_orientation') as s:
        sc_after = see(r)
        bottle_now = sc_after.find('block', near=coaster)
        if bottle_now is None:
            return s.fail('perception')
        
        # The bottle's top face seen from above is a circle.
        # If neck-down, the width is the neck diameter (1.3-1.7 cm).
        # If neck-up, the width is the body diameter (2.6-3.2 cm).
        # The box.size records (length, width) of the top face.
        top_width = bottle_now.box.size[1] # width is smaller of the two
        
        if top_width < 0.02: # less than 2cm means it's the neck
            s.note(orientation='neck_down', width=top_width)
            # It's neck-down. Need to flip and retry.
            # Pick it up again.
            dest_bottle = place_on(coaster, bottle_now, depth=bottle_len/2)
            held, why = pick_for(r, bottle_now, dest_bottle)
            if held is None:
                return s.fail(why)
            
            # Flip 180 degrees about the grip and stand it up again.
            # To flip, rotate by pi.
            res = reorient(r, held, -math.pi, pivot='grip')
            if res:
                return s.fail(res)
            
            # Re-stand it upright (it was at pi/2, flipped by -pi, now it's at -pi/2).
            # We need to get it back to pi/2.
            res = reorient(r, held, math.pi, pivot='grip') # from -pi/2 to pi/2
            if res:
                return s.fail(res)
            
            # Put it back.
            why = put(r, held, dest_bottle)
            if why:
                return s.fail(why)
        else:
            s.note(orientation='neck_up', width=top_width)

    return None

