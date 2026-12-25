from lib5 import *
import numpy as np

def find_neck_dir(bottle):
    """
    Analyzes the bottle's points to find which end is the narrower neck.
    Returns a unit vector along the bottle's axis pointing toward the neck.
    """
    pts = bottle.P
    if len(pts) == 0:
        return bottle.axis
    
    center = bottle.center
    axis = bottle.axis
    
    # Project points onto the bottle's axis to separate the two ends
    rel_pts = pts[:, :2] - center
    proj = rel_pts @ axis
    
    mask = proj > 0
    pts_plus = pts[mask]
    pts_minus = pts[~mask]
    
    def get_width(p):
        if len(p) == 0: return 1e6
        # Distance of points from the long axis in xy plane
        rel_p = p[:, :2] - center
        dist_sq = np.sum(rel_p**2, axis=1) - (rel_p @ axis)**2
        return np.mean(np.sqrt(np.maximum(dist_sq, 0)))
    
    # The end with the smaller width is the neck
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
        
        # 1. Find Coaster
        # The coaster is a flat round disc.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback: search for a block near the known coaster area
            coaster = sc.find('block', near=np.r_[0.25, 0.0], within=0.1)
        
        if coaster is None:
            return s.fail('perception')
        
        # 2. Find Cube
        # The cube is a small block sitting on the coaster.
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None:
            # If coaster is seen as 'lid', the cube might be the knob.
            # But we prefer a separate block.
            return s.fail('perception')
            
        # 3. Find Bottle
        # The bottle is lying on its side. It's long.
        # It could be a 'cup', 'lid', or 'block'.
        bottle = None
        # Try cup first
        bottle = sc.find('cup')
        if bottle is None:
            # Try lid (lying bottle often seen as lid)
            bottle = sc.find('lid')
        if bottle is None:
            # Try long block
            all_blocks = sc.all('block')
            max_len = -1
            for b in all_blocks:
                if b != coaster and b != cube:
                    if b.length > max_len and b.length > 0.05:
                        max_len = b.length
                        bottle = b
        
        if bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        # Place the cube safely aside
        cube_dest = place_aside(r, cube, dist=0.15)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # Pick the cube (mid-height) and put it away
        held_cube, why = pick_for(r, cube, cube_dest, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Pick the bottle
    with step(r, 'pick_bottle') as s:
        # Target is the coaster top.
        # We define a Place at the coaster center.
        bottle_dest = place_at(coaster.center, z=coaster.top, hover=0.1)
        
        # Grab the bottle's body mid-height.
        # Use a generous hover to avoid collisions.
        held, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held is None:
            return s.fail(why)

    # Phase 4: Stand the bottle upright
    with step(r, 'stand_up') as s:
        # Determine the neck direction from the bottle's geometry.
        # If bottle is a lid, use the axis from plate center to knob center.
        if bottle.kind == 'lid':
            # In a lying bottle seen as lid, the axis is the direction of the 'knob'
            # from the plate's middle. We can estimate it from the shape.
            v_neck = bottle.axis if hasattr(bottle, 'axis') else np.r_[1.0, 0.0]
        else:
            v_neck = find_neck_dir(bottle)
        
        # We want the neck to point UP.
        # Robot's wrist pitch: positive angle rotates the TCP DOWN (towards base).
        # If the neck points AWAY from the base, a negative angle rotates it UP.
        # If the neck points TOWARDS the base, a positive angle rotates it UP.
        
        # Current bottle position relative to base
        u_radial = np.array(held.where(r)[:2])
        u_radial /= np.linalg.norm(u_radial)
        
        neck_away = (v_neck @ u_radial) > 0
        angle = -np.pi / 2 if neck_away else np.pi / 2
        
        # Move the bottle to be over the coaster before reorienting to avoid IK issues
        # and ensure the rotation is performed in the correct radial plane.
        target_xyz = np.r_[coaster.center, 0.15]
        r.move_line(target_xyz, topdown_R(0), T=1.0)
        
        # Rotate the bottle to be vertical.
        # pivot='grip' means it rotates around the gripper.
        why = reorient(r, held, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)

    # Phase 5: Place the bottle on the coaster
    with step(r, 'place_bottle') as s:
        # Put the bottle down. The bottle is now vertical.
        # Since we are already over the target and vertical, put should be straightforward.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None
