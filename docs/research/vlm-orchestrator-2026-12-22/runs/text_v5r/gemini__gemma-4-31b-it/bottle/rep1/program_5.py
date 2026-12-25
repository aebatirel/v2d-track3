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
    
    # Project 3D points onto the long axis relative to the center
    # part.P are the points seen by the camera.
    proj = [np.dot(p[:2] - part.center, axis) for p in part.P]
    
    # Split points into two halves along the axis
    half1 = [p for p, pr in zip(part.P, proj) if pr > 0]
    half2 = [p for p, pr in zip(part.P, proj) if pr < 0]
    
    def get_avg_width(pts):
        if not pts:
            return float('inf')
        # Width is estimated by the distance of points from the long axis
        dists = [np.linalg.norm(np.cross(np.r_[p[:2] - part.center, 0], np.r_[axis, 0])) for p in pts]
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
        
        # When the cube is on the coaster, they are often seen as a single 'lid' part.
        lid_part = sc.find('lid')
        coaster_center = None
        coaster_top = None
        cube = None
        
        if lid_part:
            # lid.center is the knob's center (the cube)
            # lid.plate_top is the coaster's top
            cube = lid_part
            coaster_center = lid_part.center
            coaster_top = lid_part.plate_top
        else:
            # Look for a disc (coaster) and a block near it (cube)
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
                cube = sc.find('block', near=coaster_center, within=0.05)
            else:
                return s.fail('perception')
            
            if cube is None:
                return s.fail('perception')
                
        # Bottle detection: the longest block remaining.
        exclude = [cube]
        # Since we use center/top for coaster, we exclude the coaster part if it was a Part
        if 'coaster' in locals() and coaster:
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
        # Use a safe distance to avoid collision with the coaster/bottle.
        dest_cube = place_aside(r, cube, dist=0.1)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # The cube is small (~2cm). Use 'mid' to ensure a stable grasp.
        # If cube was seen as a 'lid', pick_for targets the knob.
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
        
        # Pick the bottle. The grasp chosen by pick_for is based on the final Place.
        # Even though we'll reorient, a mid-body grasp is usually compatible.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Move the bottle over the coaster while still lying.
        # Use the hover height of the Place to avoid hitting the coaster.
        carry(r, held_bottle, np.r_[dest_bottle.xy, dest_bottle.hover])
        
        # Determine the correct tilt to stand it up neck-up.
        neck_dir = get_neck_dir(bottle)
        foot_dir = -neck_dir
        
        # Vector from robot base to target center.
        radial_vec = np.array(coaster_center) / np.linalg.norm(coaster_center)
        
        # Logic for reorient: 
        # Positive angle turns the part's top (the side away from the base) down.
        # If the foot is on the away side, pitch positive to put foot down.
        # If the foot is on the near side, pitch negative to put foot down.
        foot_is_away = np.dot(foot_dir, radial_vec) > 0
        angle = np.pi/2 if foot_is_away else -np.pi/2
        
        # Tilt the bottle to vertical. Pivot at 'grip' for simplicity.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Lower the standing bottle onto the coaster.
        # put() will perform a minimal carry since we are already at the xy.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None

