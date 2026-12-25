from lib61 import *
import numpy as np
import math

def find_coaster(sc):
    """
    The coaster is a flat round disc fixed to the table.
    It might be seen as a 'disc', a 'lid' (if cube is on it), or a round 'block'.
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
    The cube sits on the coaster. It's a small block.
    """
    if coaster and coaster.kind == 'lid':
        # If the coaster is seen as a 'lid', the cube is effectively the knob.
        # We return the lid object because we must pick it by its knob.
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
        
        # Use 'mid' grasp for stability; for 'lid', pick_for will target the knob.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 2: Standing the Bottle ---
    with step(r, 'bottle_stand') as s:
        sc = see(r)
        coaster = find_coaster(sc)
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
        # The bottle's long axis should be vertical.
        # Use the coaster's center azimuth to keep the arm's movement natural.
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        dest_bottle = place_on(coaster, bottle, orient=('axis', coaster_az))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # --- Determine the foot and the pitch angle ---
        # The bottle's axis vector points in one of two directions.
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

        # Narrower end is the neck.
        v_foot_to_neck = axis_xy if get_avg_width(mask_pos) < get_avg_width(mask_neg) else -axis_xy
        
        # Determine pitch direction to bring the neck up.
        # v_arm is the direction from base to the coaster.
        v_arm = np.array([math.cos(coaster_az), math.sin(coaster_az)])
        dot = np.dot(v_foot_to_neck, v_arm)
        
        # Positive pitch (tilting the far end up) lifts the neck if it's pointing away from base.
        pitch_angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # Reorient the bottle to stand it up. 
        # We use pivot='grip' and target the coaster's center to maximize reachability.
        why = reorient(r, held_bottle, pitch_angle, pivot='grip', to=coaster.center)
        if why:
            # If the direct move to center fails, try reorienting in place first.
            why = reorient(r, held_bottle, pitch_angle, pivot='grip')
            if why:
                return s.fail(why)
        
        # Put the bottle upright on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
