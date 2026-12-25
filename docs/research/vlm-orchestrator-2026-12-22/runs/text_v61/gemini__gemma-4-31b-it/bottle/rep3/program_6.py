from lib61 import *
import numpy as np

def find_coaster(sc):
    """
    The coaster is a flat round disc. It might be seen as a 'disc' 
    or as a 'block' with 'shape' == 'round'.
    """
    # 1. Try to find a 'disc'
    c = sc.find('disc')
    if c:
        return c
    
    # 2. Try to find a 'block' that is round and flat
    blocks = sc.all(kind='block')
    for b in blocks:
        if b.box and b.box.shape == 'round' and b.top < 0.02:
            return b
    return None

def run(r, sk):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
    
    Strategy:
    1. Identify the coaster and the cube. The cube may be merged with 
       the coaster as a 'lid'.
    2. Remove the cube from the coaster to clear the space.
    3. Identify the bottle as the longest remaining block.
    4. Determine the bottle's neck direction.
    5. Pick the bottle and use reorient to stand it upright (neck up).
    6. Place it on the coaster.
    """
    
    with step(r, 'perception_initial') as s:
        sc = see(r)
        
        # Find Coaster and Cube
        lid = sc.find('lid')
        coaster = None
        cube = None
        
        if lid:
            # The 'lid' is the ensemble of cube (knob) and coaster (plate)
            coaster = lid
            cube = lid # We will pick the lid by its knob to move the cube
        else:
            coaster = find_coaster(sc)
            if coaster:
                # Find a small block sitting on the coaster
                cube = sc.find('block', near=coaster, within=0.05)
        
        if coaster is None:
            return s.fail('perception')
        
        # Find Bottle: The longest block that is not the cube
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
            # Place aside far enough to avoid collisions
            dest_cube = place_aside(r, cube, avoid=[coaster], dist=0.1)
            if dest_cube is None:
                return s.fail('unreachable')
            
            # If the ensemble is a 'lid', we must pick by the knob (top)
            # If it's a 'block', at='mid' is more stable.
            pick_at = 'top' if cube.kind == 'lid' else 'mid'
            
            held_cube, why = pick_for(r, cube, dest_cube, at=pick_at)
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle upright on the coaster
    # Update perceptions after moving the cube
    with step(r, 'perception_bottle') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        bottle = sc.get(bottle) or sc.find('block')
        
        if bottle is None or coaster is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # 1. Identify the neck of the bottle. 
        # The neck is the narrower end of the cylinder.
        pts_xy = [p[:2] for p in bottle.P]
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        # Project points onto the bottle's axis to find ends
        proj = [np.dot(p_xy - center_xy, axis_xy) for p_xy in pts_xy]
        perp_dists = [np.linalg.norm((p_xy - center_xy) - np.dot(p_xy - center_xy, axis_xy) * axis_xy) for p_xy in pts_xy]
        
        pos_dists = [perp_dists[i] for i in range(len(proj)) if proj[i] > 0]
        neg_dists = [perp_dists[i] for i in range(len(proj)) if proj[i] < 0]
        
        if not pos_dists or not neg_dists:
            v_neck = axis_xy
        else:
            # Narrower end is the neck
            v_neck = axis_xy if np.mean(pos_dists) < np.mean(neg_dists) else -axis_xy
        
        # 2. Destination: upright on coaster
        # For a block, place_on centers it and puts the underside on the base.
        dest_bottle = place_on(coaster, bottle)
        
        # 3. Pick the bottle for this place.
        # pick_for plans a top-down grasp.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # 4. Reorient to stand it up.
        # Robot base is at (0,0). v_base is unit vector to bottle.
        v_base = center_xy / np.linalg.norm(center_xy)
        # S > 0: neck points away from base. S < 0: neck points toward base.
        S = np.dot(v_neck, v_base)
        
        # pitch angle: > 0 turns part's top (neck) towards the base.
        # If neck is far (S > 0), tilt away (angle < 0) to lift it.
        # If neck is near (S < 0), tilt towards (angle > 0) to lift it.
        tilt_angle = -np.sign(S) * np.pi/2 if S != 0 else np.pi/2
        
        # Move to target and pitch to vertical in one motion.
        target_xy = np.array(dest_bottle.xy)
        # Pitching while moving to the coaster at a safe height.
        why = reorient(r, held_bottle, tilt_angle, pivot='grip', to=np.r_[target_xy, 0.15])
        if why:
            return s.fail(why)
        
        # 5. Place the bottle upright.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
