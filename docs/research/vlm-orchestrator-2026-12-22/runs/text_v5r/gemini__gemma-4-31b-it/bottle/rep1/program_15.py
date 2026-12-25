from lib5 import *
import numpy as np

def run(r, sk, **options):
    # 1. Perception: Identify the coaster, cube, and bottle.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the coaster and cube
        # A cube on a coaster is often seen as a 'lid' (knob=cube, plate=coaster)
        lid_part = sc.find('lid')
        disc_part = sc.find('disc')
        tray_part = sc.find('tray')
        
        if lid_part:
            coaster = lid_part
            coaster_center = lid_part.center
            coaster_top = lid_part.knob.base_top if lid_part.knob else 0.01
            cube = lid_part # The lid part itself is what we pick to move the knob
        elif disc_part:
            coaster = disc_part
            coaster_center = disc_part.center
            coaster_top = disc_part.top
            cube = sc.find('block', near=coaster_center, within=0.05)
        elif tray_part:
            coaster = tray_part
            coaster_center = tray_part.center
            coaster_top = tray_part.top
            cube = sc.find('block', near=coaster_center, within=0.05)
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

        # The bottle is the remaining block.
        exclude = [cube, coaster]
        all_blocks = sc.all('block')
        best_bottle = None
        max_len = -1
        for b in all_blocks:
            if b not in exclude:
                # Handle potential stacks (neck on body)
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
        
        # If the cube is part of a 'lid', we pick the lid (knob). 
        # Using at='top' to ensure we are gripping the cube (knob) firmly.
        pick_at = 'top' if cube.kind == 'lid' else 'mid'
        held_cube, why = pick_for(r, cube, dest_cube, at=pick_at)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 3. Stand the bottle upright on the coaster, neck up.
    with step(r, 'stand_bottle') as s:
        # Determine which end is the neck (narrower).
        axis = bottle.axis
        center = bottle.center
        # Split points into two halves along the long axis to find the neck.
        half_pos = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) > 0]
        half_neg = [p[:2] for p in bottle.P if np.dot(p[:2] - center, axis) <= 0]
        
        def get_avg_width(pts):
            if not pts: return float('inf')
            dists = [np.linalg.norm((p - center) - np.dot(p - center, axis) * axis) for p in pts]
            return np.mean(dists)
        
        # neck_dir points from center towards the neck.
        neck_dir = axis if get_avg_width(half_pos) < get_avg_width(half_neg) else -axis
        
        # Place the bottle foot on the coaster top. 
        # We use a slightly lower hover to avoid 'unreachable' at the edge of workspace.
        dest_bottle = place_at(coaster_center, z=coaster_top, hover=0.02)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            # If unreachable at coaster, try planning the grasp for a point 2cm closer to base
            # and use lower() to place it on the coaster.
            r_vec = coaster_center / np.linalg.norm(coaster_center)
            safe_xy = coaster_center - 0.02 * r_vec
            dest_bottle_safe = place_at(safe_xy, z=coaster_top, hover=0.02)
            held_bottle, why = pick_for(r, bottle, dest_bottle_safe)
            if held_bottle is None:
                return s.fail(why)
        
        # Calculate rotation angle to stand the bottle neck-up.
        # r_vec is the radial vector from the robot base to the bottle.
        r_vec = bottle.center / np.linalg.norm(bottle.center)
        # For the SO-101, if neck points away from base (neck_dir . r_vec > 0),
        # a negative pitch (angle < 0) tilts the neck up.
        angle = -np.pi/2 if np.dot(neck_dir, r_vec) > 0 else np.pi/2
        
        # Stand the bottle up using a pivot at the grip.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # The reference point is the middle of the bottle. 
        # To place the foot on the coaster, the ref point must be at coaster_top + length/2.
        target_ref_z = coaster_top + (bottle.length / 2)
        dest_bottle_ref = place_at(coaster_center, z=target_ref_z, hover=0.02)
        
        # Use compliant lower for the final placement.
        why = lower(r, held_bottle, dest_bottle_ref, speed=0.01, compliant=True)
        if why:
            return s.fail(why)
            
        let_go(r, held_bottle)
            
    return None
