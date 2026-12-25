from lib61 import *
import numpy as np
import math

def find_coaster(sc):
    """
    The coaster is a flat round disc fixed to the table.
    It can be seen as a 'disc', 'lid' (if cube is on it), or a round 'block'.
    """
    c = sc.find('disc')
    if c:
        return c
    # If cube is on it, it might be seen as a 'lid' (cube as knob, coaster as plate)
    lid = sc.find('lid')
    if lid:
        return lid
    blocks = sc.all(kind='block')
    for b in blocks:
        if b.box and b.box.shape == 'round' and b.top < 0.02:
            return b
    return None

def find_cube(sc, coaster):
    """
    The cube sits on the coaster. It's a small block.
    """
    if coaster and coaster.kind == 'lid':
        # If the coaster is seen as a 'lid', the cube is effectively the knob.
        return coaster
    
    cube = sc.find('block', near=coaster, within=0.05)
    if cube:
        # Ensure it's not the bottle (bottle is much longer)
        if cube.length < 0.05:
            return cube
    return None

def find_bottle(sc, coaster, cube):
    """
    The bottle is the longest part on the table.
    """
    bottle = None
    max_len = -1
    for p in sc.parts:
        if p == coaster or p == cube:
            continue
        if p.length > max_len:
            max_len = p.length
            bottle = p
    return bottle

def run(r, sk):
    """
    Task: Remove cube from coaster, then stand bottle on coaster neck-up.
    """
    # --- Phase 1: Perception and Clearing ---
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        if coaster is None:
            return s.fail('perception')
        
        cube = find_cube(sc, coaster)
        if cube is None:
            return s.fail('perception')
            
        bottle = find_bottle(sc, coaster, cube)
        if bottle is None:
            return s.fail('perception')

    with step(r, 'clear_coaster') as s:
        # Place the cube far enough from the coaster to avoid interference.
        dest_cube = place_aside(r, cube, avoid=[coaster.center], dist=0.15)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # If it's a 'lid', 'top' refers to the knob. Otherwise 'mid' is safer for cubes.
        grasp_type = 'top' if cube.kind == 'lid' else 'mid'
        held_cube, why = pick_for(r, cube, dest_cube, at=grasp_type)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 2: Standing the Bottle ---
    with step(r, 'bottle_stand') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        # Re-identify the bottle after moving the cube.
        bottle = None
        max_len = -1
        for p in sc.parts:
            if p == coaster: continue
            if p.length > max_len:
                max_len = p.length
                bottle = p
        
        if coaster is None or bottle is None:
            return s.fail('perception')
        
        # Goal: Centered on coaster, vertical.
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        # Use 'axis' to keep the bottle in the arm's vertical plane for better IK.
        dest_bottle = place_on(coaster, bottle, orient=('axis', coaster_az))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # --- Determine the foot and the tilt angle ---
        # The bottle's axis vector points in one of two directions.
        # We identify the 'neck' as the narrower end.
        pts_xy = np.array([p[:2] for p in bottle.P])
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        mask_pos = (pts_xy - center_xy) @ axis_xy > 0
        mask_neg = (pts_xy - center_xy) @ axis_xy < 0
        
        def get_avg_width(mask):
            if not np.any(mask): return 1.0
            p_subset = pts_xy[mask]
            ax, ay = axis_xy
            cx, cy = center_xy
            # Distance from the axis line.
            dists = np.abs((p_subset[:,0]-cx)*ay - (p_subset[:,1]-cy)*ax)
            return np.mean(dists)

        # Narrower end is the neck.
        v_foot_to_neck = axis_xy if get_avg_width(mask_pos) < get_avg_width(mask_neg) else -axis_xy
        
        # Pivot point is the middle of the foot.
        foot_xy = center_xy - v_foot_to_neck * (bottle.length / 2)
        foot_xyz = np.append(foot_xy, 0.0)
        
        # Determine pitch direction to bring the neck up.
        # v_arm is the direction from base to bottle.
        v_arm = np.array([math.cos(coaster_az), math.sin(coaster_az)])
        dot = np.dot(v_foot_to_neck, v_arm)
        
        # If foot is nearest base (dot > 0), a positive pitch (tilts far end up) lifts the neck.
        # If foot is farthest from base (dot < 0), a negative pitch lifts the neck.
        pitch_angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # To ensure IK reachability, we reorient the bottle at its current position 
        # (or slightly raised) before attempting the final 'put' to the coaster.
        # Moving the pivot to the coaster during reorient often causes 'unreachable'.
        
        # Lift the held part slightly to provide more clearance for the rotation.
        r.lift(0.05, None, 1.0)
        
        why = reorient(r, held_bottle, pitch_angle, pivot=foot_xyz, to=foot_xyz)
        if why:
            # Fallback to 'grip' pivot if the foot pivot is unreachable.
            why = reorient(r, held_bottle, pitch_angle, pivot='grip', to=foot_xyz)
            if why:
                return s.fail(why)
        
        # Now that the bottle is vertical, put it onto the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

