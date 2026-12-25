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
    
    # Use 2D projection of 3D points to determine width at ends
    # part.center is 2D, part.P are 3D (x, y, z)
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
        
        # Coaster and Cube detection
        # The cube sitting on the coaster often looks like a 'lid'.
        lid_part = sc.find('lid')
        coaster = None
        cube = None
        
        if lid_part:
            # If seen as a lid, the cube is the knob and the coaster is the plate.
            cube = lid_part
            # The plate's center is used as the coaster's center.
            # For a lid, the Part.center is the knob's center.
            # We use the center of the plate for the coaster's location.
            # Lid record does not have a separate disc.center, but its footprint is a disc.
            # We estimate the plate center as the Part.center since the knob is usually centered.
            coaster = lid_part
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
        
        # Use at='mid' for a more stable grasp on the cube
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # Coaster center
        c_xy = coaster.center
        az_to_coaster = np.arctan2(c_xy[1], c_xy[0])
        radial_vec = np.r_[np.cos(az_to_coaster), np.sin(az_to_coaster)]
        
        # Place the bottle axis along the radial vector
        dest_bottle = place_on(coaster, bottle, orient=('axis', az_to_coaster))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Determine neck and foot directions
        neck_dir = get_neck_dir(bottle)
        foot_dir = -neck_dir
        
        # The bottle's axis is now aligned with the radial vector.
        # If the foot is pointing away from the base (radial_vec), 
        # pitching pi/2 (which rotates the away-side down) will stand it upright.
        # Otherwise, pitch -pi/2.
        foot_is_away = np.dot(foot_dir, radial_vec) > 0
        angle = np.pi/2 if foot_is_away else -np.pi/2
        
        # Reorient to stand it upright using the grip as pivot
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Put the standing bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None
