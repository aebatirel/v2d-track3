from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    # 1. Perception: Find the coaster, cube, and bottle.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster might be seen as a 'disc', a 'lid' (if merged with cube), or a 'block'.
        lid_part = sc.find('lid')
        disc_part = sc.find('disc')
        
        if lid_part:
            # When seen as a lid, the cube is the knob and the coaster is the plate.
            coaster = lid_part
            cube = lid_part # pick_for on a 'lid' targets the knob.
            coaster_center = lid_part.center
            coaster_top = lid_part.knob.base_top if lid_part.knob else 0.01
        elif disc_part:
            coaster = disc_part
            coaster_center = disc_part.center
            coaster_top = disc_part.top
            # Find the cube as a block sitting on or very near the coaster.
            cube = sc.find('block', near=coaster_center, within=0.05)
            if cube is None:
                return s.fail('perception')
        else:
            # Fallback: search for the coaster as a round block.
            all_blocks = sc.all('block')
            coaster = None
            for b in all_blocks:
                if b.box and b.box.shape == 'round' and b.length < 0.1:
                    coaster = b
                    break
            if coaster is None:
                return s.fail('perception')
            coaster_center = coaster.center
            coaster_top = coaster.top
            cube = sc.find('block', near=coaster_center, within=0.05, exclude=(coaster,))
            if cube is None:
                return s.fail('perception')

        # The bottle is the longest block that is not the cube or coaster.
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
        
        # If cube is a 'lid', pick_for will grip the knob.
        # We use at='mid' to ensure a more stable grip on the cube.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # Calculate radial vector to the coaster.
        R_vec = np.array(coaster_center)
        R_dist = np.linalg.norm(R_vec)
        R_unit = R_vec / R_dist
        R_az = math.atan2(R_vec[1], R_vec[0])
        
        # Goal: bottle foot at coaster center, standing vertically.
        # We align the bottle's axis with the radial direction.
        dest_bottle = place_at(coaster_center, z=coaster_top, orient=('axis', R_az))
        
        # Identify which end is the neck (narrower) and which is the foot (wider).
        axis = bottle.axis
        center = bottle.center
        half_pos = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) > 0]
        half_neg = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) <= 0]
        
        def get_avg_width(pts):
            if not pts: return float('inf')
            # Distance of points from the central axis.
            dists = [np.linalg.norm((p - center) - np.dot(p - center, axis) * axis) for p in pts]
            return np.mean(dists)
        
        # neck_dir points from the center toward the neck.
        neck_dir = axis if get_avg_width(half_pos) < get_avg_width(half_neg) else -axis
        foot_dir = -neck_dir
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # We want to stand the bottle up by pivoting it at the foot.
        # The distance from the reference point (middle of underside) to the foot
        # is approximately half the bottle's length.
        dist_to_foot = bottle.length / 2.0
        
        # To avoid 'unreachable' errors, we pivot at the foot's expected world position.
        # The current reference point of the held bottle is held_bottle.where(r).
        # We need the current foot position in the world frame.
        current_ref = np.array(held_bottle.where(r))
        # The bottle's axis is currently aligned with its grasp; since pick_for 
        # planned for dest_bottle, we can approximate the current axis.
        # However, it's safer to use the bottle's last known axis if not yet turned.
        foot_pos = current_ref + (foot_dir * dist_to_foot)
        
        # Determine reorient angle to make the bottle neck-up.
        # If neck_dir is roughly aligned with R_unit (pointing away from base),
        # then a positive angle (tipping top towards base) will lift the far end (neck) up.
        neck_is_far = np.dot(neck_dir, R_unit) > 0
        angle = np.pi/2 if neck_is_far else -np.pi/2
        
        # Pivot at the foot to stand it up.
        why = reorient(r, held_bottle, angle, pivot=foot_pos, to=foot_pos)
        if why:
            return s.fail(why)
        
        # Final placement of the standing bottle.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None

