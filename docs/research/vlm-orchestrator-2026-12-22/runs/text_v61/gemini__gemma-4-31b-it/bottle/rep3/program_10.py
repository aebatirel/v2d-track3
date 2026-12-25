from lib61 import *
import numpy as np
import math

def find_coaster(sc):
    """
    The coaster is a flat round disc. It is usually seen as a 'disc' 
    or as a 'block' with 'shape' == 'round' and low height.
    """
    c = sc.find('disc')
    if c:
        return c
    blocks = sc.all(kind='block')
    for b in blocks:
        if b.box and b.box.shape == 'round' and b.top < 0.02:
            return b
    return None

def run(r, sk):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
    
    Strategy:
    1. Identify the coaster and the cube (which may be detected as a 'lid').
    2. Clear the coaster by moving the cube aside.
    3. Detect the bottle.
    4. Pick the bottle such that its axis is aligned with the arm's radial vector.
    5. Determine which end is the neck.
    6. Reorient the bottle to a vertical (neck up) position.
    7. Place the bottle on the coaster.
    """
    
    # --- Phase 1: Perception and Clearing ---
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        if coaster is None:
            return s.fail('perception')
        
        # The cube sits on the coaster. It might be a separate 'block' or 
        # merged with the coaster as a 'lid' (knob = cube, plate = coaster).
        cube = sc.find('block', near=coaster, within=0.05)
        lid = sc.find('lid')
        if cube is None and lid is not None:
            cube = lid
        
        if cube is None:
            return s.fail('perception')

    with step(r, 'clear_coaster') as s:
        # Find a reachable spot aside, avoiding the coaster's center
        dest_cube = place_aside(r, cube, avoid=[coaster.center], dist=0.15)
        if dest_cube is None:
            return s.fail('unreachable')
        
        # Use at='mid' for the cube to ensure a more secure grasp
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 2: Standing the Bottle ---
    with step(r, 'bottle_perception') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is the longest part remaining that isn't the coaster.
        bottle = None
        max_len = -1
        for p in sc.parts:
            if p == coaster:
                continue
            # Bottle body + neck is typically > 6cm
            if p.length < 0.06:
                continue
            if p.length > max_len:
                max_len = p.length
                bottle = p
        
        if bottle is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # To stand the bottle upright using wrist pitch, it must be held 
        # in the vertical plane containing the arm.
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        dest_bottle = place_on(coaster, bottle, orient=('axis', coaster_az))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Determine which end of the bottle is the neck.
        # Use point projections on the long axis to find the narrower end.
        pts_xy = np.array([p[:2] for p in bottle.P])
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        mask_pos = (pts_xy - center_xy) @ axis_xy > 0
        mask_neg = (pts_xy - center_xy) @ axis_xy < 0
        
        def get_avg_radius(mask):
            if not np.any(mask): return 1.0
            p_subset = pts_xy[mask]
            ax, ay = axis_xy
            cx, cy = center_xy
            # Average perpendicular distance to the axis line
            dists = np.abs((p_subset[:,0]-cx)*ay - (p_subset[:,1]-cy)*ax)
            return np.mean(dists)

        rad_pos = get_avg_radius(mask_pos)
        rad_neg = get_avg_radius(mask_neg)
        v_neck = axis_xy if rad_pos < rad_neg else -axis_xy
        
        # Radial vector from arm base to coaster center.
        v_arm = np.array([math.cos(coaster_az), math.sin(coaster_az)])
        
        # Dot product indicates if the neck points away from or towards the base.
        dot = np.dot(v_neck, v_arm)
        
        # Pitch logic:
        # If the neck points away (dot > 0), a negative pitch lifts the far end.
        # If the neck points towards (dot < 0), a positive pitch lifts the near end.
        pitch_angle = -np.pi/2 if dot > 0 else np.pi/2
        
        # To avoid reach limits (IK failures) during the turn, 
        # we move the TCP slightly towards the base during the reorient.
        current_tcp = np.array(r.tcp())
        to_point = current_tcp - np.append(0.03 * v_arm, 0)
        
        why = reorient(r, held_bottle, pitch_angle, pivot='grip', to=to_point)
        if why:
            return s.fail(why)
        
        # Place the now-vertical bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
