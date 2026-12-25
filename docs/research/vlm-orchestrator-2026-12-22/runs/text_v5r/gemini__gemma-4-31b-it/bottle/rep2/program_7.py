from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: 
       - The bottle is the longest block.
       - The coaster/cube combination may be perceived as a 'lid' (knob=cube, plate=coaster).
       - Otherwise, the coaster is a 'disc' or round 'block', and the cube is a 'block' on it.
    2. Clear the Cube:
       - Pick the cube and place it aside.
    3. Stand the Bottle:
       - Find the foot (wider end) and neck (narrower end).
       - Pick the bottle.
       - Align it radially with the robot base.
       - Pitch it (reorient) so the foot goes down.
       - Place it on the coaster.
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
        # If it's a lid, the knob's base is at the plate's top.
        ref_z = 0.0
        if cube.kind == 'lid':
            ref_z = cube.knob.base_top
        elif coaster:
            ref_z = coaster.top
            
        # Grasp the cube from the top.
        held_cube, why = pick_for(r, cube, dest_cube, at='top', ref_z=ref_z)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Fresh look to ensure we have updated coordinates.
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

        # Identify Foot vs Neck.
        # The bottle is round, so we check the average distance from the axis.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 1.0
            # Distance from point to axis line.
            dists = [abs((p[0]-c_xy[0])*u[1] - (p[1]-c_xy[1])*u[0]) for p in pts]
            return np.mean(dists)
            
        # The end with the larger width is the foot.
        if get_width(p_plus) > get_width(p_minus):
            foot_dir = u
        else:
            foot_dir = -u
            
        # The goal is to stand on the coaster.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        # To stand it up via reorient, the bottle must be radial to the arm.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        
        # Check if the foot is currently on the distal side (away from base).
        is_foot_distal = np.dot(foot_dir, arm_vec) > 0
        
        # Align the bottle's axis with the radial vector.
        # We can use a simple carry to rotate the held part.
        carry(r, held_bottle, pos, turn=az_arm)
        
        # pitch pi/2 moves the distal end down; -pi/2 moves the proximal end down.
        angle = math.pi / 2 if is_foot_distal else -math.pi / 2
        
        # Reorient about the grip to stand the bottle on its foot.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
            
        # Place the upright bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
