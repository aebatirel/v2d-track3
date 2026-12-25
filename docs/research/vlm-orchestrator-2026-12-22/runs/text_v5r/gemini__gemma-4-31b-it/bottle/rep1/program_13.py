from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    # 1. Perception: Identify the coaster, cube, and bottle.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster and cube are often seen as a 'lid' (cube=knob, coaster=plate)
        # if the cube is centered and small.
        lid_part = sc.find('lid')
        disc_part = sc.find('disc')
        
        if lid_part:
            # In this case, the 'lid' is the coaster+cube stack.
            # We treat the lid object as the cube for the purpose of picking the knob.
            coaster_center = lid_part.center
            coaster_top = lid_part.knob.base_top if lid_part.knob else 0.01
            cube = lid_part
            coaster = lid_part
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
        exclude = [cube, coaster]
        all_blocks = sc.all('block')
        best_bottle = None
        max_len = -1
        for b in all_blocks:
            if b not in exclude:
                # Handle potential stacks (body and neck)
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
        
        # Pick for 'top' to ensure we grab the knob/cube high enough to avoid the coaster.
        held_cube, why = pick_for(r, cube, dest_cube, at='top')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        dest_bottle = place_at(coaster_center, z=coaster_top)
        
        # Determine which end is the neck (narrower).
        axis = bottle.axis
        center = bottle.center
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
        
        # Move to the coaster before reorienting to keep the arm in a more stable IK region.
        # Use a simple carry.
        carry(r, held_bottle, dest_bottle)
        
        # Calculate foot position (the point that should touch the coaster).
        # While lying, foot is at table height.
        current_ref = np.array(held_bottle.where(r))
        foot_pos = np.array([
            current_ref[0] + foot_dir[0] * (bottle.length / 2),
            current_ref[1] + foot_dir[1] * (bottle.length / 2),
            coaster_top
        ])
        
        # Determine pitch angle to stand bottle neck-up.
        # v_plane is the vector from base to TCP.
        v_plane = current_ref / np.linalg.norm(current_ref)
        # If neck points away from base, a positive pitch (wrist towards base) lifts the neck.
        angle = np.pi/2 if np.dot(neck_dir, v_plane) > 0 else -np.pi/2
        
        why = reorient(r, held_bottle, angle, pivot=foot_pos, to=foot_pos)
        if why:
            return s.fail(why)
        
        # Lower the bottle onto the coaster.
        # Since the foot is already at coaster_top, we just lower it a bit more.
        why = lower(r, held_bottle, dest_bottle, speed=0.01, compliant=True)
        if why:
            return s.fail(why)
            
        let_go(r, held_bottle)
            
    return None

