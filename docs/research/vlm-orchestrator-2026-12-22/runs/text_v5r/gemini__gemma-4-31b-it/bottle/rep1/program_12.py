from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    # 1. Perception: Identify the coaster, cube, and bottle.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster and cube are often seen as a 'lid' (cube=knob, coaster=plate).
        # We prioritize finding the coaster as a 'disc' or 'lid'.
        lid_part = sc.find('lid')
        disc_part = sc.find('disc')
        
        if lid_part:
            coaster = lid_part
            cube = lid_part
            coaster_center = lid_part.center
            coaster_top = lid_part.knob.base_top if lid_part.knob else 0.01
        elif disc_part:
            coaster = disc_part
            coaster_center = disc_part.center
            coaster_top = disc_part.top
            # The cube is a block near the coaster center.
            cube = sc.find('block', near=coaster_center, within=0.05)
            if cube is None:
                return s.fail('perception')
        else:
            # Fallback: search for a round block as the coaster.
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
        # It may be split into body and neck (one block on another).
        exclude = [cube, coaster]
        all_blocks = sc.all('block')
        best_bottle = None
        max_len = -1
        for b in all_blocks:
            if b not in exclude:
                # If it's a stack, the bottom one is the bottle body.
                target = b.on if b.on and b.on not in exclude else b
                if target.length > max_len:
                    max_len = target.length
                    best_bottle = target
        bottle = best_bottle
        if bottle is None:
            return s.fail('perception')

    # 2. Remove the cube from the coaster.
    with step(r, 'clear_coaster') as s:
        dest_cube = place_aside(r, cube, dist=0.12)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # Use at='mid' to avoid the 'grasp_miss' seen in previous attempts.
        # For a 'lid', pick_for still targets the knob.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # Goal: bottle foot at coaster center.
        # Use a radial orientation to simplify the reorient pivot.
        R_vec = np.array(coaster_center)
        R_dist = np.linalg.norm(R_vec)
        R_az = math.atan2(R_vec[1], R_vec[0])
        
        dest_bottle = place_at(coaster_center, z=coaster_top, orient=('axis', R_az))
        
        # Determine which end is the neck (narrower).
        axis = bottle.axis
        center = bottle.center
        # Compare widths at both ends along the axis.
        half_pos = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) > 0]
        half_neg = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) <= 0]
        
        def get_avg_width(pts):
            if not pts: return float('inf')
            dists = [np.linalg.norm((p - center) - np.dot(p - center, axis) * axis) for p in pts]
            return np.mean(dists)
        
        # neck_dir points from center to the neck.
        neck_dir = axis if get_avg_width(half_pos) < get_avg_width(half_neg) else -axis
        foot_dir = -neck_dir
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Calculate foot position for pivoting.
        dist_to_foot = bottle.length / 2.0
        current_ref = np.array(held_bottle.where(r))
        # Foot is at table height (z=0).
        foot_pos = np.array([
            current_ref[0] + foot_dir[0] * dist_to_foot,
            current_ref[1] + foot_dir[1] * dist_to_foot,
            0.0
        ])
        
        # To stand it up, pivot at the foot.
        # If the neck is further from the base, a positive angle lifts it.
        neck_is_far = np.dot(neck_dir, R_vec / R_dist) > 0
        angle = np.pi/2 if neck_is_far else -np.pi/2
        
        # Stand the bottle up.
        why = reorient(r, held_bottle, angle, pivot=foot_pos, to=foot_pos)
        if why:
            return s.fail(why)
        
        # Place the now-vertical bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None

