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
       - If a 'lid' is seen, pick it by its top (the cube) and move it aside.
       - Otherwise, look for a 'block' on a 'disc' and move it.
    3. Stand Bottle:
       - Identify the neck (narrower end) of the bottle.
       - Pick the bottle for a destination on the coaster.
       - Lift it high to ensure the reorientation arc is clear of the table.
       - Use wrist pitch to rotate the bottle from horizontal to vertical (neck-up).
       - Place it on the coaster.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find Coaster and Cube
        # The coaster is a disc. If the cube is on it, it's often seen as a 'lid'.
        lid = sc.find('lid')
        coaster = None
        cube = None
        
        if lid:
            coaster = lid
            # The 'knob' of the lid is the cube.
            cube = lid 
        else:
            coaster = sc.find('disc')
            if coaster:
                cube = sc.find('block', near=coaster, within=0.05)
        
        if coaster is None:
            return s.fail('perception')
        
        # 2. Find Bottle: The longest block that is not the cube.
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
            # If cube is a 'lid', picking 'at=top' grips the knob.
            dest_cube = place_aside(r, cube, avoid=[coaster])
            if dest_cube is None:
                return s.fail('unreachable')
                
            # Use 'top' grasp to ensure we grab the cube (knob) part of the lid.
            held_cube, why = pick_for(r, cube, dest_cube, at='top')
            if held_cube is None:
                return s.fail(why)
                
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle upright on the coaster
    # Re-look to get the updated coaster position (it might have been a lid)
    sc = see(r)
    coaster = sc.find('disc') or sc.find('block', near=None, within=None) # Fallback
    if coaster is None:
        # Use previous coaster if not seen again, but usually it's a disc now.
        # We need the center of the coaster.
        pass 

    with step(r, 'stand_bottle') as s:
        # Update bottle and coaster in current look
        bottle = sc.get(bottle) or sc.find('block')
        coaster = sc.find('disc')
        if bottle is None or coaster is None:
            return s.fail('perception')

        # Determine the neck direction (unit vector from foot to neck)
        pts_xy = [p[:2] for p in bottle.P]
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        proj = [np.dot(p_xy - center_xy, axis_xy) for p_xy in pts_xy]
        dist_sq = [np.sum((p_xy - center_xy - np.dot(p_xy - center_xy, axis_xy) * axis_xy)**2) for p_xy in pts_xy]
        
        pos_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] > 0]
        neg_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] < 0]
        
        if not pos_dist or not neg_dist:
            neck_dir = axis_xy
        else:
            # Narrower end is the neck
            neck_dir = axis_xy if np.mean(pos_dist) < np.mean(neg_dist) else -axis_xy
        
        # Target: upright on coaster
        dest_bottle = place_on(coaster, bottle)
        
        # Pick bottle across the body
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # LIFT HIGH to avoid collisions during reorientation
        r.lift(0.1)
        
        # Calculate tilt angle to stand it neck-up
        # vec_to_bottle is the arm's reach direction
        vec_to_bottle = center_xy
        dot = np.dot(neck_dir, vec_to_bottle)
        
        # Logic: angle = pi/2 (fingers point away from base) lifts the near end.
        # If dot > 0, neck is far end -> we want near end (foot) to go down, neck up.
        # This requires angle = -pi/2.
        # If dot < 0, neck is near end -> we want near end (neck) to go up.
        # This requires angle = pi/2.
        tilt_angle = np.pi/2 if dot < 0 else -np.pi/2
        
        # Move to a safe height and position for reorientation
        target_xy = np.array(dest_bottle.xy)
        # Reorient while moving towards the coaster center at a safe height
        why = reorient(r, held_bottle, tilt_angle, pivot='grip', to=np.r_[target_xy, 0.15])
        if why:
            return s.fail(why)
        
        # Place the bottle upright
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
