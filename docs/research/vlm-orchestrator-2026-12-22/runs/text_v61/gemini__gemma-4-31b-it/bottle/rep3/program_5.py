from lib61 import *
import numpy as np

def run(r, sk):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
    
    Strategy:
    1. Perception:
       - The coaster and cube may be seen as a single 'lid' part (cube = knob, coaster = plate).
       - The bottle is the longest 'block' on the table.
    2. Clear Coaster:
       - If a 'lid' is seen, the cube is the knob; pick and move it aside.
       - Otherwise, look for a 'block' on a 'disc' and move it.
    3. Stand Bottle:
       - Analyze bottle points to identify the neck (narrower end).
       - Determine whether the neck is near or far from the robot base.
       - Pick the bottle using a grasp suitable for the final placement.
       - Use reorient to pitch the bottle from horizontal to vertical (neck up).
       - Place it on the coaster.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find Coaster and Cube
        # If cube is on coaster, they are often merged into a 'lid'
        lid = sc.find('lid')
        coaster = None
        cube = None
        
        if lid:
            coaster = lid
            cube = lid # The 'knob' of the lid is the cube
        else:
            coaster = sc.find('disc')
            if coaster:
                cube = sc.find('block', near=coaster, within=0.05)
        
        if coaster is None:
            return s.fail('perception')
        
        # 2. Find Bottle: The longest block that is not the cube
        blocks = sc.all(kind='block')
        bottle = None
        max_len = -1
        for b in blocks:
            if b == cube:
                continue
            if b.length > max_len:
                max_len = b.length
                bottle = b
        
        if bottle is None:
            return s.fail('perception')

    # Phase 1: Remove the cube from the coaster
    if cube is not None:
        with step(r, 'clear_coaster') as s:
            # Place aside avoid the coaster's location
            dest_cube = place_aside(r, cube, avoid=[coaster])
            if dest_cube is None:
                return s.fail('unreachable')
                
            # If cube is a 'lid', pick_for(at='top') grips the knob
            held_cube, why = pick_for(r, cube, dest_cube, at='top')
            if held_cube is None:
                return s.fail(why)
                
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle upright on the coaster
    # Re-look to update positions after clearing the cube
    sc = see(r)
    coaster = sc.find('disc')
    bottle = sc.get(bottle) or sc.find('block')
    
    if bottle is None or coaster is None:
        # Fallback if one is missed; use previous if available
        if bottle is None: bottle = sc.find('block')
        if coaster is None: coaster = sc.find('disc')
        if bottle is None or coaster is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # Determine neck direction (unit vector from foot to neck)
        # The neck is the narrower end of the bottle
        pts_xy = [p[:2] for p in bottle.P]
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        proj = [np.dot(p_xy - center_xy, axis_xy) for p_xy in pts_xy]
        # Distance from the bottle axis for each point
        perp_dists = [np.linalg.norm((p_xy - center_xy) - np.dot(p_xy - center_xy, axis_xy) * axis_xy) for p_xy in pts_xy]
        
        pos_dists = [perp_dists[i] for i in range(len(proj)) if proj[i] > 0]
        neg_dists = [perp_dists[i] for i in range(len(proj)) if proj[i] < 0]
        
        if not pos_dists or not neg_dists:
            v_neck = axis_xy
        else:
            # The narrower end (smaller average distance to axis) is the neck
            v_neck = axis_xy if np.mean(pos_dists) < np.mean(neg_dists) else -axis_xy
        
        # Destination: upright on coaster
        dest_bottle = place_on(coaster, bottle)
        
        # Pick the bottle for this place
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Reorient logic:
        # Robot base is at (0,0). Vector from base to bottle:
        r_base = center_xy / np.linalg.norm(center_xy)
        # Dot product tells us if neck points away (S > 0) or towards (S < 0) the base
        S = np.dot(v_neck, r_base)
        
        # API: angle > 0 turns the part's top (neck) towards the base.
        # If neck is far (S > 0), tilting it 'away' from base (angle < 0) makes it go up.
        # If neck is near (S < 0), tilting it 'towards' base (angle > 0) makes it go up.
        tilt_angle = -np.sign(S) * np.pi/2
        
        # Execute reorientation while moving to the coaster at a safe height
        target_xy = np.array(dest_bottle.xy)
        why = reorient(r, held_bottle, tilt_angle, pivot='grip', to=np.r_[target_xy, 0.15])
        if why:
            return s.fail(why)
        
        # Place the bottle upright on the coaster
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
