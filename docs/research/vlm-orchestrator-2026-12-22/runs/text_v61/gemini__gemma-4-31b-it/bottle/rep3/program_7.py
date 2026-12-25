from lib61 import *
import numpy as np

def find_coaster(sc):
    """
    The coaster is a flat round disc. It might be seen as a 'disc' 
    or as a 'block' with 'shape' == 'round'.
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
    1. Identify the coaster and the cube. The cube may be merged with 
       the coaster as a 'lid'.
    2. Remove the cube from the coaster to clear the space.
    3. Identify the bottle as the longest remaining block.
    4. Determine the bottle's neck direction by analyzing the radii of the two halves.
    5. Pick the bottle and reorient it to be vertical before moving to the coaster.
    6. Place it on the coaster.
    """
    
    with step(r, 'perception_initial') as s:
        sc = see(r)
        
        # Identify coaster and cube
        lid = sc.find('lid')
        coaster = None
        cube = None
        
        if lid:
            coaster = lid
            # If a lid is seen, the knob is the cube. 
            # To remove only the cube, we need to treat it as a separate object.
            # Since we can't easily split a 'lid', we will try to find a block 
            # sitting on the lid's plate.
            cube = sc.find('block', near=lid, within=0.05)
            if cube is None:
                # If not found as block, we might have to pick the lid by its knob.
                # However, that would move the coaster too. 
                # We hope sc.find('block') works or that it is not a lid.
                cube = lid
        else:
            coaster = find_coaster(sc)
            if coaster:
                cube = sc.find('block', near=coaster, within=0.05)
        
        if coaster is None:
            return s.fail('perception')
        
        # Find Bottle: The longest block that is not the cube or coaster
        blocks = sc.all(kind='block')
        bottle = None
        max_len = -1
        for b in blocks:
            if b == cube or b == coaster:
                continue
            if b.length > max_len:
                max_len = b.length
                bottle = b
        
        if bottle is None:
            return s.fail('perception')

    # Phase 1: Remove the cube from the coaster
    if cube is not None:
        with step(r, 'clear_coaster') as s:
            # Ensure we don't move the coaster if the cube is seen as a lid
            if cube.kind == 'lid':
                # Try to find a smaller block on top first
                sc_check = see(r)
                small_block = sc_check.find('block', near=cube, within=0.03)
                if small_block:
                    cube = small_block
                else:
                    # If we must pick the 'lid', we'll risk it, but the task 
                    # requires the cube to be off and the bottle on the coaster.
                    # If we move the coaster, we fail.
                    s.note("Cube merged into lid; trying to pick as lid")
            
            dest_cube = place_aside(r, cube, avoid=[coaster], dist=0.1)
            if dest_cube is None:
                return s.fail('unreachable')
            
            # Use 'mid' grasp for the cube for better stability
            held_cube, why = pick_for(r, cube, dest_cube, at='mid')
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle upright on the coaster
    with step(r, 'perception_bottle') as s:
        sc = see(r)
        coaster = find_coaster(sc)
        bottle = sc.get(bottle) or sc.find('block')
        if bottle is None or coaster is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # 1. Identify the neck of the bottle.
        # The neck is the narrower end of the cylinder.
        pts_xy = np.array([p[:2] for p in bottle.P])
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        # Project points onto the bottle's axis to split it into two halves
        projs = np.dot(pts_xy - center_xy, axis_xy)
        
        # Calculate average distance from axis for each half
        def get_avg_radius(mask):
            if not np.any(mask): return float('inf')
            half_pts = pts_xy[mask]
            # Project points onto plane perpendicular to axis
            # dist = |(P - C) - ((P - C) . axis) * axis|
            diff = half_pts - center_xy
            proj_on_axis = np.outer(np.dot(diff, axis_xy), axis_xy)
            perp = diff - proj_on_axis
            return np.mean(np.linalg.norm(perp, axis=1))

        rad_pos = get_avg_radius(projs > 0)
        rad_neg = get_avg_radius(projs < 0)
        
        # Narrower end is the neck
        v_neck = axis_xy if rad_pos < rad_neg else -axis_xy
        
        # 2. Destination: upright on coaster
        dest_bottle = place_on(coaster, bottle)
        
        # 3. Pick the bottle
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # 4. Reorient to vertical
        # Robot base at (0,0). V_arm is vector to TCP.
        v_arm = np.array(held_bottle.where(r)[:2])
        v_arm /= np.linalg.norm(v_arm)
        
        # Dot product determines if rotation should be positive or negative
        S = np.dot(v_neck, v_arm)
        # Based on V_rot = V_arm x Z, for S > 0, angle = -pi/2 makes neck point up.
        tilt_angle = -np.sign(S) * np.pi/2 if S != 0 else np.pi/2
        
        # To avoid IK warnings, reorient first near the pick location, then move.
        # We use pivot='grip' and rotate to a safe height.
        why = reorient(r, held_bottle, tilt_angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # 5. Place the bottle upright.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
