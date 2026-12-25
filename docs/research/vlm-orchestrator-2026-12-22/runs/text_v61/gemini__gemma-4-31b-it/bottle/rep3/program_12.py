from lib61 import *
import numpy as np
import math

def find_coaster(sc):
    """
    The coaster is a flat round disc fixed to the table.
    It may be seen as a 'disc', a 'lid' (if the cube is on it), or a round 'block'.
    """
    c = sc.find('disc')
    if c:
        return c
    
    # If cube is on it, it might be seen as a 'lid'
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
    The cube sits on the coaster. It's typically a small block.
    """
    # If the coaster was seen as a lid, the cube is essentially the knob.
    # We can't pick the knob separately, but the lid part's center is the knob's center.
    if coaster and coaster.kind == 'lid':
        # We return the lid as the 'cube' but will use a 'top' grasp.
        return coaster
    
    # Otherwise, look for a small block near the coaster.
    cube = sc.find('block', near=coaster, within=0.05)
    if cube:
        # Ensure it's not the bottle (bottle is much longer)
        if cube.length < 0.05:
            return cube
    return None

def find_bottle(sc, coaster, cube):
    """
    The bottle is the longest part.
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
        dest_cube = place_aside(r, cube, avoid=[coaster.center], dist=0.10)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # If the cube is actually a 'lid' part, we MUST grasp the top (the knob).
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
        # The cube is gone; find the bottle again.
        bottle = None
        max_len = -1
        for p in sc.parts:
            if p == coaster: continue
            if p.length > max_len:
                max_len = p.length
                bottle = p
        
        if coaster is None or bottle is None:
            return s.fail('perception')
        
        # Target position: centered on coaster.
        # We use 'axis' for orientation to keep the bottle in the arm's vertical plane.
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        dest_bottle = place_on(coaster, bottle, orient=('axis', coaster_az))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Determine neck vs foot.
        # Narrower end is the neck.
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
            dists = np.abs((p_subset[:,0]-cx)*ay - (p_subset[:,1]-cy)*ax)
            return np.mean(dists)

        width_pos = get_avg_width(mask_pos)
        width_neg = get_avg_width(mask_neg)
        
        # Vector pointing from foot to neck.
        v_foot_to_neck = axis_xy if width_pos < width_neg else -axis_xy
        
        # Pivot at the foot. Foot is -length/2 from center along v_foot_to_neck.
        foot_xy = center_xy - v_foot_to_neck * (bottle.length / 2)
        foot_xyz = np.append(foot_xy, 0.0)
        
        # We want the neck to go up.
        # If foot is nearest the base, a positive angle tilts the far end up.
        # If foot is farthest from the base, a negative angle tilts the near end up.
        v_arm = np.array([math.cos(coaster_az), math.sin(coaster_az)])
        dot = np.dot(v_foot_to_neck, v_arm)
        
        # pitch_angle > 0 tilts the part's top (the side facing the arm's base) towards the base.
        # Let's use a simpler approach: we want the bottle to end up vertical.
        # To avoid IK issues, we reorient while moving the pivot towards the coaster.
        pitch_angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # Pivot is the foot, target is the coaster's center.
        # Moving the pivot to the target while rotating prevents 'unreachable' IK failures.
        target_pivot = np.append(np.array(coaster.center), 0.0)
        
        why = reorient(r, held_bottle, pitch_angle, pivot=foot_xyz, to=target_pivot)
        if why:
            # Fallback: try pivot='grip' if specific foot pivot fails
            why = reorient(r, held_bottle, pitch_angle, pivot='grip', to=target_pivot)
            if why:
                return s.fail(why)
        
        # Put the standing bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

