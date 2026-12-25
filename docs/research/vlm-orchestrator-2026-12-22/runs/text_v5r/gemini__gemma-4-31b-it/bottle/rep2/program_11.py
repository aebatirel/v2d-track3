from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception:
       - The cube sitting on the coaster is likely detected as a 'lid' (knob = cube, plate = coaster).
       - The bottle is the longest 'block'.
    2. Clear the Cube:
       - If 'lid' is found, pick it (grasping the knob) and place it aside.
       - Otherwise, find the 'disc' (coaster) and the nearest 'block' (cube).
    3. Stand the Bottle:
       - Use pick_for with orient=('axis', 0) to align the bottle along the x-axis.
       - Use bottle.P to identify the foot (wider end).
       - Carry the bottle over the coaster, then reorient it about the foot to stand it upright.
       - Lower and release.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify the Coaster and Cube
        # The cube on the coaster often matches the 'lid' pattern (plate + knob).
        lid = sc.find('lid')
        if lid:
            cube = lid
            coaster_center = lid.knob.center
            coaster_top = lid.base_top
        else:
            coaster = sc.find('disc')
            if coaster:
                coaster_center = coaster.center
                coaster_top = coaster.top
                # Cube is the block nearest the coaster
                cube = sc.find('block', near=coaster_center, within=0.05)
            else:
                # Fallback for coaster as a round block
                blocks = sc.all('block')
                coaster = None
                for b in blocks:
                    if b.box and b.box.shape == 'round' and b.length < 0.1:
                        coaster = b
                        break
                if coaster:
                    coaster_center = coaster.center
                    coaster_top = coaster.top
                    cube = sc.find('block', near=coaster_center, within=0.05, exclude=[coaster])
                else:
                    return s.fail('perception')

        # 2. Identify the Bottle
        blocks = sc.all('block')
        bottle = None
        if blocks:
            # Bottle is the longest block
            bottle = max(blocks, key=lambda b: b.length)
            if bottle == cube:
                # If the cube was the longest (unlikely), we need another block
                others = [b for b in blocks if b != cube]
                if others:
                    bottle = max(others, key=lambda b: b.length)

        if cube is None or bottle is None:
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        # Place the cube aside to clear the coaster
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # If cube is a 'lid', pick_for grasps the knob automatically.
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh look to ensure bottle hasn't moved
        sc = see(r)
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)
        
        # Determine the foot (wider end) of the bottle using its points
        u = bottle.axis
        c = np.array(bottle.center)
        P = bottle.P
        # Project points onto axis to split into two halves
        p_plus = [p for p in P if np.dot(p[:2] - c, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c, u) < 0]
        
        def get_radius(pts):
            if not pts: return 0.0
            # Mean distance from the axis
            return np.mean([np.linalg.norm(np.cross(p[:2] - c, u)) for p in pts])
            
        # The end with the larger radius is the body/foot.
        foot_dir = u if get_radius(p_plus) > get_radius(p_minus) else -u
        
        # We want the bottle to stand at the coaster's center.
        dest_bottle = place_at(coaster_center, z=coaster_top)
        
        # Pick the bottle and align its long axis to azimuth 0 (x-axis).
        held_bottle, why = pick_for(r, bottle, dest_bottle, orient=('axis', 0))
        if held_bottle is None:
            return s.fail(why)
            
        # Manually carry to the coaster first so we can reorient over it.
        # orient=('axis', 0) ensures it's aligned to [1, 0, 0] during the carry.
        carry(r, held_bottle, dest_bottle, turn=0, height=0.1)
        
        # Current orientation: bottle axis is [1, 0, 0].
        # Find which end is the foot relative to this current orientation.
        # foot_dir was relative to bottle.axis.
        is_foot_distal = np.dot(foot_dir, bottle.axis) > 0
        foot_dir_current = np.array([1, 0, 0]) if is_foot_distal else np.array([-1, 0, 0])
        
        # The reference point (held_bottle.where) is the bottle center.
        pos_now = held_bottle.where(r)
        foot_pos = pos_now + foot_dir_current * (bottle.length / 2.0)
        
        # Pitch the wrist to stand the bottle up.
        # If foot is distal (+x), angle pi/2 pitches distal end down.
        angle = math.pi / 2 if foot_dir_current[0] > 0 else -math.pi / 2
        
        why = reorient(r, held_bottle, angle, pivot=foot_pos, 
                       to=np.r_[coaster_center, coaster_top], keep_above=0.01)
        if why:
            return s.fail(why)
            
        # Lower the bottle onto the coaster.
        # use lower + let_go instead of put because put does its own carry.
        lower(r, held_bottle, dest_bottle, speed=0.01)
        let_go(r, held_bottle)

    return None

