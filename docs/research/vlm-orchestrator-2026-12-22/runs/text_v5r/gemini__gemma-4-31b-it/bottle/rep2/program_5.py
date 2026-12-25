from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Identify the coaster, the cube, and the bottle.
    2. Clear the cube from the coaster using a robust pick (at='mid').
    3. Identify the bottle's foot vs neck using point cloud width.
    4. Pick the bottle and align it radially with the robot base.
    5. Use reorient to stand the bottle upright (neck up).
    6. Place the bottle on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify the Bottle: the longest block lying on its side.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
        
        # 2. Identify the Coaster: can be a 'disc', a 'lid' (if cube is on it), 
        # or a 'block' with a round top.
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            # Fallback: round block
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        
        # 3. Identify the Cube: the block that isn't the bottle, 
        # or the 'knob' of the 'lid' if identified as such.
        cube = None
        if coaster and coaster.kind == 'lid':
            # If the coaster was seen as a lid, the cube is the knob.
            # We treat the lid part as the cube for picking.
            cube = coaster
        elif blocks:
            others = [b for b in blocks if b != bottle]
            if others:
                # The cube is the smaller of the remaining blocks.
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
            
        # Use at='mid' to ensure a firm grip on the cube.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh scene to get accurate positions after clearing the cube.
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            for b in sc.all('block'):
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)
        
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Identify Foot vs Neck using point cloud spread along the axis.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        # Split points into two ends along the axis to compare widths.
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 1.0
            # Width is average distance of points to the axis line.
            dists = [np.linalg.norm(np.cross(p[:2] - c_xy, u)) for p in pts]
            return np.mean(dists)
            
        # The neck is narrower than the body.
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
            
        # Align the bottle radially with the robot base to enable standing it up.
        # The bottle's axis azimuth is the direction it is lying in.
        az_bottle = math.atan2(bottle.axis[1], bottle.axis[0])
        
        # Carry the bottle and turn it so its axis is radial.
        pos = held_bottle.where(r)
        carry(r, held_bottle, pos, turn=az_bottle)
        
        # Re-calculate current arm azimuth and radial vector.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        
        # Determine if the foot is at the distal end (away from robot base).
        is_foot_distal = np.dot(foot_dir, arm_vec) > 0
        
        # In SO-101, reorient angle pi/2 pitches the wrist down (distal end goes down).
        # angle = pi/2 -> distal end moves down; angle = -pi/2 -> proximal end moves down.
        angle = math.pi / 2 if is_foot_distal else -math.pi / 2
        
        # Stand the bottle upright.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
            
        # Place the upright bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
