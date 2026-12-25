from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    # 1. Perception: Find the coaster, cube, and bottle.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Coaster is a flat round disc.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback: look for a round block that might be the coaster.
            all_blocks = sc.all('block')
            for b in all_blocks:
                if b.box and b.box.shape == 'round' and b.length < 0.1:
                    coaster = b
                    break
        
        if coaster is None:
            return s.fail('perception')
        
        coaster_center = coaster.center
        coaster_top = coaster.top
        
        # Cube is a small block near the center of the coaster.
        cube = sc.find('block', near=coaster_center, within=0.05)
        if cube is None:
            # Try finding any block that is 'on' the coaster.
            for b in sc.all('block'):
                if b.on == coaster:
                    cube = b
                    break
            if cube is None:
                return s.fail('perception')
                
        # Bottle is the remaining block (the longest one).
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

    # 2. Remove the cube from the coaster.
    with step(r, 'clear_coaster') as s:
        dest_cube = place_aside(r, cube, dist=0.1)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # Pick cube using 'mid' to ensure a secure grasp.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # We want the bottle's long axis to be aligned with the radial vector from the base.
        R_vec = np.array(coaster_center)
        R_norm = np.linalg.norm(R_vec)
        R_unit = R_vec / R_norm
        R_az = math.atan2(R_vec[1], R_vec[0])
        
        # Goal: bottle's foot at coaster center, z = coaster_top.
        # Orient the bottle's axis along the radial direction.
        dest_bottle = place_at(coaster_center, z=coaster_top, orient=('axis', R_az))
        
        # Identify the foot vs neck.
        # The neck is the narrower end of the bottle.
        axis = bottle.axis
        center = bottle.center
        
        # Separate points into two halves along the bottle's axis.
        half_pos = []
        half_neg = []
        for p in bottle.P:
            proj = np.dot(p[:2] - center, axis)
            if proj > 0:
                half_pos.append(p[:2])
            else:
                half_neg.append(p[:2])
        
        def get_avg_width(pts):
            if not pts: return float('inf')
            # Average distance from the axis: ||(p-center) - ((p-center).axis)*axis||
            dists = []
            for p in pts:
                diff = p - center
                proj_len = np.dot(diff, axis)
                proj_vec = proj_len * axis
                dists.append(np.linalg.norm(diff - proj_vec))
            return np.mean(dists)
        
        # Neck is the half with smaller average width.
        # neck_dir is the unit vector pointing towards the neck.
        if get_avg_width(half_pos) < get_avg_width(half_neg):
            neck_dir = axis
        else:
            neck_dir = -axis
            
        # Foot direction is opposite to the neck direction.
        foot_dir = -neck_dir
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Since we use orient=('axis', R_az), the bottle's axis will be aligned with R_unit.
        # Determine if the foot is at the 'near' end (towards base) or 'far' end (away from base).
        # Foot is far if foot_dir is aligned with R_unit.
        foot_is_far = np.dot(foot_dir, R_unit) > 0
        
        # Reorient to stand it up:
        # A pitch of pi/2 rotates the 'far' end down and the 'near' end up.
        # A pitch of -pi/2 rotates the 'near' end down and the 'far' end up.
        angle = np.pi/2 if foot_is_far else -np.pi/2
        
        # Pivot at 'grip' to tilt the bottle from horizontal to vertical.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Put the standing bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None
