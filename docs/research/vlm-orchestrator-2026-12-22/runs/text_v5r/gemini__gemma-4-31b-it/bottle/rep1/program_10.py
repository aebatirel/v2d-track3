from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    # 1. Perception: Find the coaster, cube, and bottle.
    # Based on practice scene logs, the coaster+cube is often seen as a 'lid'.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is either seen as a 'lid' (cube+coaster merged) or a 'disc'.
        lid_part = sc.find('lid')
        disc_part = sc.find('disc')
        
        if lid_part:
            coaster = lid_part
            cube = lid_part # Picking the 'lid' picks the knob (the cube).
            coaster_center = lid_part.center
            coaster_top = lid_part.knob.base_top if lid_part.knob else 0.01
        elif disc_part:
            coaster = disc_part
            coaster_center = disc_part.center
            coaster_top = disc_part.top
            cube = sc.find('block', near=coaster_center, within=0.05)
            if cube is None:
                return s.fail('perception')
        else:
            # Fallback for coaster as a round block.
            all_blocks = sc.all('block')
            for b in all_blocks:
                if b.box and b.box.shape == 'round' and b.length < 0.1:
                    coaster = b
                    coaster_center = b.center
                    coaster_top = b.top
                    break
            if coaster is None:
                return s.fail('perception')
            cube = sc.find('block', near=coaster_center, within=0.05, exclude=(coaster,))
            if cube is None:
                return s.fail('perception')

        # Bottle is the long block.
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
        
        # If cube is a 'lid', pick_for grips the knob (the cube).
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # Reference the coaster center for final placement.
        R_vec = np.array(coaster_center)
        R_unit = R_vec / np.linalg.norm(R_vec)
        R_az = math.atan2(R_vec[1], R_vec[0])
        
        # Goal: foot at coaster center, neck up.
        # align bottle's long axis with the radial direction.
        dest_bottle = place_at(coaster_center, z=coaster_top, orient=('axis', R_az))
        
        # Identify the foot vs neck. The neck is the narrower end.
        # The bottle's axis points from center towards one end.
        axis = bottle.axis
        center = bottle.center
        half_pos = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) > 0]
        half_neg = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) <= 0]
        
        def get_avg_width(pts):
            if not pts: return float('inf')
            dists = [np.linalg.norm((p - center) - np.dot(p - center, axis) * axis) for p in pts]
            return np.mean(dists)
        
        # neck_dir is unit vector towards the narrow end.
        neck_dir = axis if get_avg_width(half_pos) < get_avg_width(half_neg) else -axis
        foot_dir = -neck_dir
        
        # Pick the bottle for the radial orientation.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Determine reorient angle to put the foot down.
        # If the bottle axis is aligned with the radial vector (R_unit):
        # a positive pitch (angle > 0) rotates the "near" end down.
        # a negative pitch (angle < 0) rotates the "far" end down.
        foot_is_far = np.dot(foot_dir, R_unit) > 0
        angle = -np.pi/2 if foot_is_far else np.pi/2
        
        # Pivot at grip to tilt from horizontal to vertical.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Final place.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None
