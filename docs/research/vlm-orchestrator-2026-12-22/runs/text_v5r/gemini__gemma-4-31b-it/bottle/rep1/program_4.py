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
    
    # project 3D points onto the long axis
    proj = [np.dot(p[:2] - part.center, axis) for p in part.P]
    
    half1 = [p for p, pr in zip(part.P, proj) if pr > 0]
    half2 = [p for p, pr in zip(part.P, proj) if pr < 0]
    
    def get_avg_width(pts):
        if not pts:
            return float('inf')
        # Average distance of points from the long axis
        dists = [np.linalg.norm(np.cross(np.r_[p[:2] - part.center, 0], np.r_[axis, 0])) for p in pts]
        return np.mean(dists)
    
    if get_avg_width(half1) < get_avg_width(half2):
        return axis
    else:
        return -axis

def run(r, sk, **options):
    # 1. Perception: Find the coaster, cube, and bottle.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The cube sitting on the coaster often looks like a 'lid' (knob on plate).
        lid_part = sc.find('lid')
        coaster = None
        cube = None
        
        if lid_part:
            cube = lid_part
            # For a lid, the center is the knob's center (the cube).
            # We treat the lid part as the cube for picking.
            # The coaster is the 'plate' part of the lid.
            coaster = lid_part # We can use the lid's center/radius as a proxy for the coaster.
        else:
            coaster = sc.find('disc')
            if coaster is None:
                all_blocks = sc.all('block')
                for b in all_blocks:
                    if b.box and b.box.shape == 'round':
                        coaster = b
                        break
            
            if coaster:
                cube = sc.find('block', near=coaster.center, within=0.05)
            else:
                return s.fail('perception')
            
            if cube is None:
                return s.fail('perception')
                
        # Bottle detection
        exclude = [cube, coaster]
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
        dest_cube = place_aside(r, cube, dist=0.1)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # To avoid hitting the coaster (the 'plate' if cube is a lid),
        # we grasp the cube high. Cube is ~2cm, coaster is ~1cm.
        # pads_above is the height of the pads' lower edge from the bottom.
        held_cube, why = pick_for(r, cube, dest_cube, at='top', pads_above=0.015)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # The reference point for a standing bottle is the center of its foot.
        # place_on creates a Place at the base's top.
        dest_bottle = place_on(coaster, bottle)
        
        # pick_for will find a grasp compatible with the standing final pose.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # To make reorientation robust, we carry the bottle to the destination 
        # while it is still lying, then rotate it to stand it up.
        # carry() moves the held part to the place's xy.
        carry(r, held_bottle, dest_bottle)
        
        # Determine bottle's orientation to calculate the correct pitch angle.
        neck_dir = get_neck_dir(bottle)
        foot_dir = -neck_dir
        
        # Vector from base to target.
        c_xy = dest_bottle.xy
        radial_vec = np.r_[c_xy[0], c_xy[1]] / np.linalg.norm(c_xy)
        
        # If foot points away from base, a positive pitch (away-side down) stands it up.
        # Otherwise, a negative pitch (near-side down) stands it up.
        foot_is_away = np.dot(foot_dir, radial_vec) > 0
        angle = np.pi/2 if foot_is_away else -np.pi/2
        
        # Reorient while at the destination. 
        # We use pivot='grip' as it's simple and usually reachable once centered.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Now put the standing bottle down. 
        # Since we already carried it and reoriented it, put() will mainly handle the descent.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None
