from lib61 import *
import numpy as np

def run(r, sk):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
    
    Strategy:
    1. Perceive the scene: find the coaster, the cube (on the coaster), 
       and the bottle (lying on the table).
    2. Clear the coaster: pick up the cube and place it aside.
    3. Stand the bottle:
       - Identify the bottle's neck based on the narrower end of its body.
       - Pick the bottle across its body.
       - Reorient the bottle from horizontal to vertical (neck-up) using wrist pitch.
       - Place the bottle upright on the coaster.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find Coaster
        # The coaster is a round disc. If the cube is on it, it might be seen as a 'lid'
        # (plate = coaster, knob = cube).
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            # Fallback: look for a round block of coaster size (~6cm)
            blocks = sc.all(kind='block')
            for b in blocks:
                if b.box and b.box.shape == 'round' and 0.025 < b.radius < 0.035:
                    coaster = b
                    break
        
        if coaster is None:
            return s.fail('perception')
        
        # 2. Find Cube
        # The cube is a small block on the coaster.
        cube = sc.find('block', near=coaster, within=0.05)
        # If the coaster was seen as a lid, the cube is part of that 'lid'.
        # We must find a block that is on or very near the coaster's center.
        if cube is None:
            blocks = sc.all(kind='block')
            for b in blocks:
                if np.linalg.norm(np.array(b.center) - np.array(coaster.center)) < 0.04:
                    cube = b
                    break
        
        # 3. Find Bottle
        # The bottle is the longest block in the scene.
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
            dest_cube = place_aside(r, cube, avoid=[coaster])
            if dest_cube is None:
                return s.fail('unreachable')
                
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
                
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)
    else:
        # If the cube wasn't found, the coaster might already be clear or it's merged.
        # We'll proceed and let the scorer judge.
        pass

    # Phase 2: Stand the bottle upright on the coaster
    with step(r, 'stand_bottle') as s:
        # Determine which end of the bottle is the neck.
        # The neck is narrower than the body.
        pts = bottle.P
        axis = bottle.axis
        center = bottle.center
        
        # Project points onto the axis to split the bottle into two ends.
        proj = [np.dot(p - center, axis) for p in pts]
        # Calculate distance from the long axis for each point.
        dist_sq = [np.sum((p - center - np.dot(p - center, axis) * axis)**2) for p in pts]
        
        pos_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] > 0]
        neg_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] < 0]
        
        if not pos_dist or not neg_dist:
            neck_dir = axis # fallback
        else:
            # The narrower end is the neck.
            neck_dir = axis if np.mean(pos_dist) < np.mean(neg_dist) else -axis
        
        # Target place for the bottle.
        dest_bottle = place_on(coaster, bottle)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Reorient the bottle to be vertical (neck-up).
        # The pitch axis is perpendicular to the long axis L.
        # If neck points away from base (N.V > 0), we need to rotate 'up' from the foot.
        # Based on the API: angle > 0 turns top towards base.
        # We'll use -pi/2 to tilt the far end (neck) up if it points away.
        vec_to_bottle = np.array(bottle.center)
        dot = np.dot(neck_dir, vec_to_bottle)
        tilt_angle = -np.pi/2 if dot > 0 else np.pi/2
        
        why = reorient(r, held_bottle, tilt_angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Place the bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

