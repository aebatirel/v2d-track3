from lib61 import *
import numpy as np
import math

def find_coaster(sc):
    """
    The coaster is a flat round disc fixed to the table.
    It may be seen as a 'disc', a round 'block', or as part of a 'lid' if the cube is on it.
    """
    c = sc.find('disc')
    if c:
        return c
    # If the cube is on it, the whole thing might be seen as a 'lid'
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
    The cube sits on the coaster. If coaster is a 'lid', the cube is its knob.
    """
    if coaster and coaster.kind == 'lid':
        return coaster
    cube = sc.find('block', near=coaster, within=0.05)
    if cube:
        # Ensure it's not the bottle
        if cube.length < 0.06:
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
        
        # If the cube is seen as a 'lid' (merged with coaster), pick_for uses the knob.
        # Otherwise, use 'mid' for a standard block pick.
        grasp_type = 'mid' if cube.kind == 'block' else 'auto'
        held_cube, why = pick_for(r, cube, dest_cube, at=grasp_type)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 2: Standing the Bottle ---
    with step(r, 'bottle_stand') as s:
        # Refresh scene to get current positions
        sc = see(r)
        coaster = find_coaster(sc)
        bottle = find_bottle(sc, coaster, None)
        
        if coaster is None or bottle is None:
            return s.fail('perception')
        
        # Goal: Centered on coaster, vertical.
        # Orient is set to 'axis' of the coaster's center to facilitate movement.
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        dest_bottle = place_on(coaster, bottle, orient=('axis', coaster_az))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # --- Identify Foot vs Neck ---
        # Split points along the bottle's axis to determine which end is narrower.
        axis_xy = np.array(bottle.axis)
        center_xy = np.array(bottle.center)
        pts_xy = np.array([p[:2] for p in bottle.P])
        
        dist_along = (pts_xy - center_xy) @ axis_xy
        half_pos = pts_xy[dist_along > 0]
        half_neg = pts_xy[dist_along < 0]
        
        def get_avg_radius(pts):
            if len(pts) == 0: return 1.0
            # Distance of points to the axis line: |(p-c) x axis|
            diffs = pts - center_xy
            cross_prod = np.cross(diffs, axis_xy)
            return np.mean(np.abs(cross_prod))

        # The end with the smaller average radius is the neck.
        # u_neck is the unit vector from foot to neck.
        if get_avg_radius(half_pos) < get_avg_radius(half_neg):
            u_neck = axis_xy
        else:
            u_neck = -axis_xy
        
        # --- Calculate Pitch Angle ---
        # v_arm is the direction from base to the bottle.
        v_arm = np.array([math.cos(coaster_az), math.sin(coaster_az)])
        dot = np.dot(u_neck, v_arm)
        
        # If neck points away from base (dot > 0), pitch pi/2 (hand points away) lifts it.
        # If neck points towards base (dot < 0), pitch -pi/2 (hand points towards) lifts it.
        pitch_angle = (np.pi / 2) if dot > 0 else (-np.pi / 2)
        
        # We must use a 3D point for 'to'.
        target_3d = np.r_[coaster.center, coaster.top + 0.01]
        
        # Stand the bottle up.
        why = reorient(r, held_bottle, pitch_angle, pivot='grip', to=target_3d)
        if why:
            # Attempt reorient in place if the integrated move failed.
            why = reorient(r, held_bottle, pitch_angle, pivot='grip')
            if why:
                return s.fail(why)
        
        # Put the bottle upright on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

