from lib5 import *
import numpy as np

def get_neck_dir(part):
    """
    Determine the direction of the neck of the bottle.
    The neck is the narrower end of the bottle's long axis.
    """
    axis = part.axis
    if axis is None:
        # This shouldn't happen for a block with a box
        return np.r_[1.0, 0.0]
    
    # Project points onto the axis to split the part into two halves
    proj = [np.dot(p - part.center, axis) for p in part.P]
    # Split points into two groups based on their projection along the axis
    half1 = [p for p, pr in zip(part.P, proj) if pr > 0]
    half2 = [p for p, pr in zip(part.P, proj) if pr < 0]
    
    def get_avg_width(pts):
        if not pts:
            return float('inf')
        # Average distance of points from the long axis
        dists = [np.linalg.norm(np.cross(p - part.center, axis)) for p in pts]
        return np.mean(dists)
    
    # The end with the smaller average width is the neck
    if get_avg_width(half1) < get_avg_width(half2):
        return axis
    else:
        return -axis

def run(r, sk, **options):
    # 1. Perception: Find the coaster, cube, and bottle.
    # Note: Based on test results, the coaster + cube is often perceived as a 'lid'.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Coaster and Cube detection
        # The cube sitting on the coaster often looks like a 'knob' on a 'plate', making it a 'lid'.
        lid_part = sc.find('lid')
        coaster = None
        cube = None
        
        if lid_part:
            # If seen as a lid, the cube is the knob and the coaster is the plate.
            # Picking the lid will grasp the knob (cube).
            cube = lid_part
            coaster = lid_part
        else:
            coaster = sc.find('disc')
            if coaster is None:
                # Fallback: coaster might be seen as a block.
                # We look for a flat round-ish block.
                all_blocks = sc.all('block')
                for b in all_blocks:
                    if b.box and b.box.shape == 'round':
                        coaster = b
                        break
            
            if coaster:
                cube = sc.find('block', near=coaster.center, within=0.05)
            else:
                return s.fail('perception') # Cannot find coaster
            
            if cube is None:
                return s.fail('perception') # Cannot find cube
                
        # Bottle detection
        # The bottle is a block lying on its side. It may be seen as one block or two.
        # We exclude the cube and coaster from the search.
        exclude = [cube, coaster]
        bottle = sc.find('block', exclude=exclude)
        
        # If multiple blocks are found, the bottle is the longest one.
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

    # 2. Remove the cube from the coaster
    with step(r, 'clear_coaster') as s:
        # We use place_aside to find a clear spot on the table.
        dest_cube = place_aside(r, cube, dist=0.1)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # If the cube is part of a 'lid', pick_for(r, lid, place) grasps the knob.
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # To stand the bottle, we first align its axis with the arm's vertical plane.
        # This ensures a wrist pitch will move the bottle into a vertical position.
        az_to_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        
        # Place target: centered on coaster, axis aligned with the radial vector.
        dest_bottle = place_on(coaster, bottle, orient=('axis', az_to_coaster))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Calculate neck direction to ensure it is upright (foot down).
        neck_dir = get_neck_dir(bottle)
        foot_dir = -neck_dir
        
        # The bottle's axis is now aligned with the radial vector from base to coaster.
        # If the foot is pointing away from the base, a positive pitch (pi/2) 
        # rotates the away-side down.
        radial_vec = np.r_[np.cos(az_to_coaster), np.sin(az_to_coaster)]
        foot_is_away = np.dot(foot_dir, radial_vec) > 0
        
        angle = np.pi/2 if foot_is_away else -np.pi/2
        
        # Reorient to stand it upright.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Put the standing bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None

