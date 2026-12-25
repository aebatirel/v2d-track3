from lib61 import *
import numpy as np
import math

def find_coaster(sc):
    """
    The coaster is a round disc. It may be detected as:
    1. A 'disc'.
    2. A 'lid' (where the plate is the coaster and the knob is the cube).
    3. A 'block' with a round top and low height.
    """
    # 1. Try finding a disc
    c = sc.find('disc')
    if c:
        return c
    
    # 2. Try finding a lid (common when cube is on it)
    lid = sc.find('lid')
    if lid:
        # We treat the lid as the coaster for now.
        # The plate's underside is the reference point for a lid.
        return lid
    
    # 3. Try finding a round block
    blocks = sc.all(kind='block')
    for b in blocks:
        if b.box and b.box.shape == 'round' and b.top < 0.02:
            return b
    return None

def find_cube(sc, coaster):
    """
    The cube sits on the coaster.
    """
    # If the coaster was detected as a lid, the cube is the knob.
    if coaster and coaster.kind == 'lid':
        # The library doesn't provide the knob as a separate Part,
        # but we can treat the 'lid' part as the thing to be moved.
        return coaster
    
    # Otherwise, look for a small block near the coaster.
    if coaster:
        cube = sc.find('block', near=coaster, within=0.05)
        if cube:
            return cube
    return None

def find_bottle(sc, coaster, cube):
    """
    The bottle is the longest remaining part.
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
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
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
        # Find a reachable spot aside to move the cube.
        dest_cube = place_aside(r, cube, avoid=[coaster.center], dist=0.10)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # Use mid-height grasp for the cube.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 2: Standing the Bottle ---
    with step(r, 'bottle_stand') as s:
        # Look again to update bottle and coaster positions.
        sc = see(r)
        coaster = find_coaster(sc)
        bottle = find_bottle(sc, coaster, None) # Cube is gone
        if coaster is None or bottle is None:
            return s.fail('perception')
        
        # Radial azimuth to the coaster.
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        
        # Define the destination: standing on the coaster, aligned radially.
        # This ensures pick_for picks it up in the arm's vertical plane.
        dest_bottle = place_on(coaster, bottle, orient=('axis', coaster_az))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Determine which end of the bottle is the neck (the narrower end).
        pts_xy = np.array([p[:2] for p in bottle.P])
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        mask_pos = (pts_xy - center_xy) @ axis_xy > 0
        mask_neg = (pts_xy - center_xy) @ axis_xy < 0
        
        def get_avg_width(mask):
            if not np.any(mask): return 1.0
            p_subset = pts_xy[mask]
            # Perpendicular distance to axis: |(p-c) x axis|
            ax, ay = axis_xy
            cx, cy = center_xy
            dists = np.abs((p_subset[:,0]-cx)*ay - (p_subset[:,1]-cy)*ax)
            return np.mean(dists)

        width_pos = get_avg_width(mask_pos)
        width_neg = get_avg_width(mask_neg)
        
        # Vector pointing towards the neck.
        v_neck = axis_xy if width_pos < width_neg else -axis_xy
        
        # Radial vector from base to bottle.
        v_arm = np.array([math.cos(coaster_az), math.sin(coaster_az)])
        
        # Determine pitch angle for reorient:
        # Positive angle lifts the near end (towards base).
        # Negative angle lifts the far end (away from base).
        # We want the neck to be the end that is lifted up.
        dot = np.dot(v_neck, v_arm)
        if dot > 0:
            # Neck is at the far end -> lift far end.
            pitch_angle = -np.pi/2
        else:
            # Neck is at the near end -> lift near end.
            pitch_angle = np.pi/2
        
        # Perform the reorientation to stand the bottle up.
        # pivot='grip' is usually safest; move slightly toward base to avoid IK limits.
        current_tcp = np.array(r.tcp())
        to_point = current_tcp - np.append(0.02 * v_arm, 0)
        
        why = reorient(r, held_bottle, pitch_angle, pivot='grip', to=to_point)
        if why:
            return s.fail(why)
        
        # Put the vertical bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
