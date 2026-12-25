from lib5 import *
import numpy as np

def find_neck_dir(bottle):
    """
    Analyzes the bottle's points to find which end is the narrower neck.
    Returns a unit vector along the bottle's axis pointing toward the neck.
    """
    pts = bottle.P
    center = bottle.center
    axis = bottle.axis
    
    # Project points onto the bottle's axis to separate the two ends
    # axis is a unit xy vector. We project the xy parts of the points.
    rel_pts = pts[:, :2] - center
    proj = rel_pts @ axis
    
    mask = proj > 0
    pts_plus = pts[mask]
    pts_minus = pts[~mask]
    
    def get_width(p):
        if len(p) == 0: return 1e6
        # Distance of points from the long axis (in xy plane)
        rel_p = p[:, :2] - center
        dist_sq = np.sum(rel_p**2, axis=1) - proj[mask if p is pts_plus else ~mask]**2
        # Due to noise, dist_sq might be slightly negative
        return np.mean(np.sqrt(np.maximum(dist_sq, 0)))
    
    if get_width(pts_plus) < get_width(pts_minus):
        return axis
    else:
        return -axis

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster and stand a bottle upright (neck up) on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is a flat round disc. If the cube is on it, it may be seen as a 'lid'.
        # Otherwise, it's a 'disc' or a 'block' with shape='round'.
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        if coaster is None:
            # Fallback: look for a round block that fits coaster dimensions
            all_blocks = sc.all('block')
            for b in all_blocks:
                if b.box and b.box.shape == 'round' and 0.05 < b.radius < 0.07:
                    coaster = b
                    break
        
        if coaster is None:
            return s.fail('perception')
        
        # The bottle is the other main object, usually the longest block.
        all_blocks = sc.all('block')
        bottle = None
        max_len = -1
        for b in all_blocks:
            # Exclude things that are part of the coaster/cube assembly
            if b.on == coaster:
                continue
            # In some cases, the bottle might be misidentified as a cup
            # but usually it's a block.
            if b.length > max_len:
                max_len = b.length
                bottle = b
        
        if bottle is None:
            bottle = sc.find('cup')
            
        if bottle is None:
            return s.fail('perception')
        
        # The cube is the part on the coaster.
        # If coaster is a 'lid', the cube is the 'knob'.
        # If coaster is a 'disc' or 'block', the cube is a block on it.
        cube = None
        if coaster.kind == 'lid':
            # The lid itself is the (coaster + cube) assembly. 
            # Picking the 'lid' will pick the knob (cube).
            cube = coaster
        else:
            cube = sc.find('block', near=coaster, within=0.05)
            
        if cube is None:
            # If we can't find a cube, we can't clear the coaster.
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        # Place the cube aside.
        cube_dest = place_aside(r, cube, dist=0.1)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # For a lid, pick_for will target the knob.
        held_cube, why = pick_for(r, cube, cube_dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'prepare_bottle') as s:
        # Identify the neck direction (unit vector).
        v_neck = find_neck_dir(bottle)
        s.note(v_neck=v_neck)
        
        # We will pick the bottle at its center and stand it up.
        # The destination is the coaster's center.
        # We use a dummy place for pick_for to get a central grasp.
        bottle_pick_dest = place_at(bottle.center)
        
    with step(r, 'pick_bottle') as s:
        held, why = pick_for(r, bottle, bottle_pick_dest)
        if held is None:
            return s.fail(why)

    with step(r, 'stand_up') as s:
        # Move to the coaster area, aligned with the robot's radial plane (az=0).
        # This allows us to use the wrist pitch (reorient) to stand the bottle up.
        r.move_line(np.r_[coaster.center, 0.1], topdown_R(0.0), T=2.0)
        
        # The bottle is held horizontally. We need to rotate it to be vertical.
        # Wrist pitch (reorient) rotates around the Y-axis (square to the radial plane).
        # With topdown_R(0), the X-axis is radial.
        # Positive angle rotates the "top" towards the base, moving the +X end down and -X end up.
        
        # Project the neck vector onto the current radial axis [1, 0, 0].
        # v_neck is in world frame.
        neck_radial = v_neck[0]
        
        if neck_radial > 0:
            # Neck is at the far end (+X). Rotate it up.
            # Rotating -pi/2 moves the +X end up.
            angle = -np.pi / 2
        else:
            # Neck is at the near end (-X). Rotate it up.
            # Rotating +pi/2 moves the -X end up.
            angle = np.pi / 2
            
        s.note(reorient_angle=angle)
        why = reorient(r, held, angle, pivot='grip')
        if why:
            return s.fail(why)

    with step(r, 'place_bottle') as s:
        # The bottle is now vertical. The grasp is at the center of the bottle.
        # To put the foot on the coaster, the TCP must be length/2 above the coaster.
        target_z = coaster.top + (bottle.length / 2.0)
        bottle_dest = place_at(coaster.center, z=target_z, hover=target_z + 0.05)
        
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None

