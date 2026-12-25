from lib61 import *
import numpy as np

def run(r, sk):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
    
    Strategy:
    1. Perceive the scene: identify the coaster, the cube on it, and the lying bottle.
    2. Clear the coaster: pick up the cube and place it aside.
    3. Stand the bottle:
       - Identify the bottle's neck (the narrower end).
       - Pick the bottle across its body.
       - Use wrist pitch (reorient) to move the bottle from horizontal to vertical.
       - Place it upright on the coaster.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find Coaster: Look for a round disc.
        coaster = sc.find('disc')
        if coaster is None:
            # In some cases, the cube on top might make it look like a 'lid'.
            lid = sc.find('lid')
            if lid:
                coaster = lid
            else:
                # Fallback: look for a round block of coaster size (~6cm)
                blocks = sc.all(kind='block')
                for b in blocks:
                    if b.box and b.box.shape == 'round' and 0.025 < b.radius < 0.035:
                        coaster = b
                        break
        
        if coaster is None:
            return s.fail('perception')
        
        # 2. Find Cube: A small block near the coaster's center.
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None:
            blocks = sc.all(kind='block')
            for b in blocks:
                if np.linalg.norm(np.array(b.center) - np.array(coaster.center)) < 0.04:
                    cube = b
                    break
        
        # 3. Find Bottle: The longest block in the scene.
        blocks = sc.all(kind='block')
        bottle = None
        max_len = -1
        for b in blocks:
            if b == cube:
                continue
            if b.length > max_len:
                max_len = b.length
                bottle = b
        
        # If not found as block, it might be seen as a cup lying on its side.
        if bottle is None:
            cups = sc.all(kind='cup')
            for c in cups:
                if c.length > max_len:
                    max_len = c.length
                    bottle = c
        
        if bottle is None:
            return s.fail('perception')

    # Phase 1: Remove the cube from the coaster
    if cube is not None:
        with step(r, 'clear_coaster') as s:
            dest_cube = place_aside(r, cube, avoid=[coaster])
            if dest_cube is None:
                return s.fail('unreachable')
                
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
                
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
    
    # Phase 2: Stand the bottle upright on the coaster
    with step(r, 'stand_bottle') as s:
        # Determine which end of the bottle is the neck.
        # We use only the xy components of the points P and center.
        pts_xy = [p[:2] for p in bottle.P]
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        # Project points onto the axis to split the bottle into two ends.
        proj = [np.dot(p_xy - center_xy, axis_xy) for p_xy in pts_xy]
        # Calculate distance from the long axis for each point (radius).
        dist_sq = [np.sum((p_xy - center_xy - np.dot(p_xy - center_xy, axis_xy) * axis_xy)**2) for p_xy in pts_xy]
        
        pos_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] > 0]
        neg_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] < 0]
        
        if not pos_dist or not neg_dist:
            neck_dir = axis_xy # fallback
        else:
            # The narrower end (smaller average radius) is the neck.
            neck_dir = axis_xy if np.mean(pos_dist) < np.mean(neg_dist) else -axis_xy
        
        # Target place for the bottle (upright on coaster).
        dest_bottle = place_on(coaster, bottle)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Reorient the bottle to be vertical (neck-up).
        # Analysis of SO-101 wrist pitch: 
        # When picked up across the body, bottle axis is roughly perpendicular to the arm's plane.
        # A rotation of +pi/2 around the wrist pitch axis moves the far end of the bottle up.
        vec_to_bottle = center_xy - np.array([0, 0])
        dot = np.dot(neck_dir, vec_to_bottle)
        
        # If dot > 0, neck points away from base (far end). +pi/2 stands it up neck-up.
        # If dot < 0, neck points towards base (near end). -pi/2 stands it up neck-up.
        tilt_angle = np.pi/2 if dot > 0 else -np.pi/2
        
        why = reorient(r, held_bottle, tilt_angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Place the bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
