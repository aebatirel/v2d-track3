from lib5 import *
import numpy as np

def get_neck_dir(part):
    """
    Determine the direction of the neck of the bottle.
    The neck is the narrower end of the bottle's long axis.
    """
    axis = part.axis
    if axis is None:
        return np.r_[1.0, 0.0]
    
    # Project points onto the long axis relative to the center
    proj = [np.dot(p[:2] - part.center, axis) for p in part.P]
    
    # Split points into two halves along the axis
    half1 = [p for p, pr in zip(part.P, proj) if pr > 0]
    half2 = [p for p, pr in zip(part.P, proj) if pr < 0]
    
    def get_avg_width(pts):
        if not pts:
            return float('inf')
        # Width is estimated by the distance of points from the long axis
        # Cross product in 2D is essentially a scalar
        dists = [np.abs(np.cross(np.r_[p[:2] - part.center, 0], np.r_[axis, 0])) for p in pts]
        return np.mean(dists)
    
    # The narrower half contains the neck
    if get_avg_width(half1) < get_avg_width(half2):
        return axis
    else:
        return -axis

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
            # lid.knob.base_top is the coaster's top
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
        if 'coaster' in locals() and coaster: # Using a simple if-check now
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
        
        # Pick the bottle. pick_for uses the destination to plan the grasp.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Determine the correct tilt to stand it up neck-up.
        neck_dir = get_neck_dir(bottle)
        foot_dir = -neck_dir
        
        # Vector from robot base to target center to determine "top" vs "bottom".
        # The side of the part furthest from the base is the "top".
        radial_vec = np.array(coaster_center) / (np.linalg.norm(coaster_center) + 1e-6)
        
        # If the foot is pointing away from the base, it's on the "top" side.
        # angle = pi/2 pivots the top side down towards the base.
        foot_is_away = np.dot(foot_dir, radial_vec) > 0
        angle = np.pi/2 if foot_is_away else -np.pi/2
        
        # Tilt the bottle to vertical. Pivot at 'grip' (TCP).
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Put the standing bottle on the coaster.
        # Since the bottle is now vertical, put() will carry its target (foot)
        # to the coaster_center and lower it.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None
