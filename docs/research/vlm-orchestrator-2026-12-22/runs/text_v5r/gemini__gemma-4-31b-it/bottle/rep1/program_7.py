from lib5 import *
import numpy as np

def run(r, sk, **options):
    # 1. Perception: Find the coaster, cube, and bottle.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The cube on the coaster might be seen as a 'lid' (knob=cube, plate=coaster).
        lid_part = sc.find('lid')
        coaster_center = None
        coaster_top = None
        cube = None
        
        if lid_part:
            # lid.center is the knob's center (the cube)
            cube = lid_part
            coaster_center = lid_part.knob.center
            coaster_top = lid_part.knob.base_top
        else:
            # Look for a disc (coaster)
            coaster = sc.find('disc')
            if coaster is None:
                # Fallback to round block for coaster
                all_blocks = sc.all('block')
                for b in all_blocks:
                    if b.box and b.box.shape == 'round':
                        coaster = b
                        break
            
            if coaster:
                coaster_center = coaster.center
                coaster_top = coaster.top
                # Find the block nearest to the coaster (the cube)
                cube = sc.find('block', near=coaster_center, within=0.05)
            else:
                return s.fail('perception')
            
            if cube is None:
                return s.fail('perception')
                
        # Bottle detection: the longest block remaining.
        exclude = [cube]
        if 'coaster' in locals(): # corrected check
            exclude.append(coaster)
            
        all_blocks = sc.all('block')
        best_bottle = None
        max_len = -1
        for b in all_blocks:
            if b not in exclude:
                if b.length > max_len:
                    max_len = b.length
                    best_bottle = b
        bottle = best_bottle
        
        if bottle is None:
            return s.fail('perception')

    # 2. Remove the cube from the coaster.
    with step(r, 'clear_coaster') as s:
        dest_cube = place_aside(r, cube, dist=0.1)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # Pick cube with 'mid' to ensure it's grasped securely.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # Goal: bottle's foot at coaster center, z = coaster_top.
        dest_bottle = place_at(coaster_center, z=coaster_top)
        
        # Determine which end of the bottle is the neck.
        # Use the points and the axis.
        axis = bottle.axis
        proj = [np.dot(p[:2] - bottle.center, axis) for p in bottle.P]
        half_pos = [p for p, pr in zip(bottle.P, proj) if pr > 0]
        half_neg = [p for p, pr in zip(bottle.P, proj) if pr < 0]
        
        def get_avg_width(pts):
            if not pts: return float('inf')
            return np.mean([np.linalg.norm(np.cross(p[:2] - bottle.center, axis)) for p in pts])
        
        # neck_is_pos is True if the neck is in the direction of bottle.axis
        neck_is_pos = get_avg_width(half_pos) < get_avg_width(half_neg)
        
        # Pick the bottle. pick_for for a place_at usually aligns the long axis with the radial vector R.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # In most cases, pick_for aligns the bottle.axis with the radial vector R = TCP/|TCP|.
        # If neck_is_pos, the neck is at TCP + L/2 * R (far) and foot is at TCP - L/2 * R (near).
        # To stand it up (neck up), we need the foot to go down.
        # angle = -pi/2 tilts the 'near' end (TCP - L/2 * R) down.
        # angle = pi/2 tilts the 'far' end (TCP + L/2 * R) down.
        angle = -np.pi/2 if neck_is_pos else np.pi/2
        
        # Pivot at 'grip' to tilt the bottle to vertical.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Put the standing bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None
