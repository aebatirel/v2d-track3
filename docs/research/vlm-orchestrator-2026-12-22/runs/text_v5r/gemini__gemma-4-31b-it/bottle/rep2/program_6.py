from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: Find coaster (disc/block), cube (block on coaster), and bottle (longest block).
    2. Clear Cube: Pick the cube and place it aside. Use at='top' and proper ref_z.
    3. Stand Bottle:
       a. Identify the foot (wider end) vs the neck (narrower end).
       b. Pick the bottle and align it radially with the robot base.
       c. Reorient the bottle to stand it upright (neck up) using pitch.
       d. Place the bottle on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the Bottle: the longest block lying on its side.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
        
        # Identify the Coaster: priority is 'disc', then a round 'block'.
        coaster = sc.find('disc')
        if coaster is None:
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        
        # Identify the Cube: 
        # 1. A block that is 'on' the coaster.
        # 2. A 'lid' part (where the knob is the cube and plate is the coaster).
        # 3. The smallest block that is not the bottle.
        cube = None
        lid_part = sc.find('lid')
        if lid_part:
            cube = lid_part
        else:
            for b in blocks:
                if b != bottle and b.on == coaster:
                    cube = b
                    break
            if cube is None and blocks:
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
        # Move the cube away from the coaster.
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Handle the cube picking. If it's a 'lid', ref_z is the plate's top.
        ref_z = 0.0
        if cube.kind == 'lid':
            ref_z = cube.knob.base_top
        elif coaster:
            ref_z = coaster.top
            
        # Using at='top' often helps avoid collisions with the base (coaster) 
        # and provides a more secure grip for small cubes.
        held_cube, why = pick_for(r, cube, dest_cube, at='top', ref_z=ref_z)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh scene to get updated positions.
        sc = see(r)
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)
        
        # Redetermine coaster from the new look.
        coaster = sc.find('disc')
        if coaster is None:
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        if coaster is None:
            return s.fail('perception')

        # Identify Foot vs Neck using point cloud spread along the axis.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        # Separate points into the two ends of the bottle's long axis.
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 1.0
            # 2D distance from point p to axis line C + tU: |(p-C) x U|
            dists = [abs((p[0]-c_xy[0])*u[1] - (p[1]-c_xy[1])*u[0]) for p in pts]
            return np.mean(dists)
            
        # The neck is significantly narrower than the body.
        if get_width(p_plus) < get_width(p_minus):
            neck_dir = u
        else:
            neck_dir = -u
        foot_dir = -neck_dir
            
        # Target is the center of the coaster.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        # 1. Align bottle radially.
        # We want the bottle's axis to be aligned with the radial vector from the robot base.
        # This allows reorient (pitch) to stand the bottle upright.
        az_bottle = math.atan2(bottle.axis[1], bottle.axis[0])
        pos = held_bottle.where(r)
        carry(r, held_bottle, pos, turn=az_bottle)
        
        # 2. Determine pitch direction.
        # Re-calculate radial vector based on current position.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        
        # If foot_dir aligns with arm_vec, the foot is at the distal end.
        is_foot_distal = np.dot(foot_dir, arm_vec) > 0
        
        # In SO-101, reorient angle pi/2 pitches the wrist down (distal end moves down).
        # To stand on the foot, distal end must move down if foot is distal.
        angle = math.pi / 2 if is_foot_distal else -math.pi / 2
        
        # Stand the bottle upright about the grip.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
            
        # 3. Place the upright bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
