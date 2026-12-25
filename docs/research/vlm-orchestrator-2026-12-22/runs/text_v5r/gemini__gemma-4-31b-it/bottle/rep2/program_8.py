from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: 
       - Identify the Bottle as the longest block.
       - Identify the Coaster as a disc or a round block.
       - Identify the Cube as a block sitting on the coaster (or the knob of a 'lid').
    2. Clear the Cube:
       - Pick the cube using a mid-height grasp for stability.
       - Place it aside.
    3. Stand the Bottle:
       - Identify the foot (wider end) vs the neck (narrower end).
       - Pick the bottle for a destination at the coaster's centre.
       - Align the bottle axis with the robot's radial vector.
       - Perform a pitch rotation (reorient) to move the bottle from horizontal to vertical,
         ensuring the foot ends up on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the Bottle: the longest block.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
        
        # Identify Coaster and Cube.
        # The library often sees a small block on a larger disc as a 'lid'.
        lid = sc.find('lid')
        if lid:
            coaster = lid
            cube = lid  # pick_for on a lid grabs the knob (the cube)
        else:
            coaster = sc.find('disc')
            if coaster is None:
                # Fallback: look for a round block as the coaster.
                for b in blocks:
                    if b.box and b.box.shape == 'round':
                        coaster = b
                        break
            
            cube = None
            if coaster:
                # Find block sitting on the coaster.
                for b in blocks:
                    if b != bottle and b.on == coaster:
                        cube = b
                        break
                if cube is None and blocks:
                    # Fallback: smallest block that isn't the bottle.
                    others = [b for b in blocks if b != bottle]
                    if others:
                        cube = min(others, key=lambda b: b.length)
        
        if coaster is None or bottle is None or cube is None:
            s.note(found_coaster=coaster is not None, 
                   found_bottle=bottle is not None, 
                   found_cube=cube is not None)
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        # Place the cube 15cm away.
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Determine the height to grasp.
        ref_z = 0.0
        if cube.kind == 'lid':
            # If perceived as lid, the cube is the knob.
            ref_z = cube.knob.base_top
        elif coaster:
            # Otherwise, it sits on the coaster top.
            ref_z = coaster.top
            
        # Use 'mid' grasp for the cube to avoid slips.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid', ref_z=ref_z)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Fresh look to ensure updated coordinates after moving the cube.
        sc = see(r)
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)
        
        coaster = sc.find('disc')
        if coaster is None:
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        if coaster is None:
            return s.fail('perception')

        # Identify Foot vs Neck based on point spread.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        # Split points into two halves along the bottle's axis.
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 0.0
            # Distance from points to the axis line.
            dists = [abs((p[0]-c_xy[0])*u[1] - (p[1]-c_xy[1])*u[0]) for p in pts]
            return np.mean(dists)
            
        # The end with the larger width is the foot.
        foot_dir = u if get_width(p_plus) > get_width(p_minus) else -u
            
        # The goal is to stand the bottle's foot on the coaster.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        # To stand it up via reorient, the bottle must be radial to the arm.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        
        # 1. Align bottle axis with the arm's radial vector and lift it for safety.
        # topdown_R rotates the wrist; since it's a top-down grasp, this rotates the bottle in XY.
        r.move_line(np.r_[pos, 0.12], topdown_R(az_arm), T=1.5)
        
        # 2. Determine rotation direction based on whether the foot is distal (away from base).
        # Current pos is the center of the bottle.
        is_foot_distal = np.dot(foot_dir, arm_vec) > 0
        
        # Pitch pi/2 turns the hand horizontal (pointing away from base).
        # If the foot is distal, a positive pitch will rotate the distal end down.
        angle = math.pi / 2 if is_foot_distal else -math.pi / 2
        
        # 3. Reorient to stand the bottle. 
        # keep_above=0.05 ensures it doesn't hit the table during rotation.
        why = reorient(r, held_bottle, angle, pivot='grip', keep_above=0.05)
        if why:
            return s.fail(why)
            
        # 4. Place the upright bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

