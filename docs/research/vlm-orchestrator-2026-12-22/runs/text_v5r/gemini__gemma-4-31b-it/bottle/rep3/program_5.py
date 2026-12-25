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
        
        # Identify coaster. It can be a disc or the base of a 'lid' if the cube is on it.
        coaster = sc.find('disc')
        lid_part = sc.find('lid')
        
        if coaster is None and lid_part is not None:
            # If seen as a lid, the plate is the coaster.
            coaster = lid_part
        
        if coaster is None:
            return s.fail('perception')
        
        # Identify cube. It's the part on the coaster or the knob of the lid.
        cube = None
        if lid_part is not None:
            # For a lid, the 'lid' part identity covers the knob; pick_for will target the knob.
            cube = lid_part
        else:
            cube = sc.find('block', near=coaster, within=0.05)
            
        if cube is None:
            # If no block is on the disc, maybe the cube was not seen or identified.
            # We check if any block is near the coaster.
            all_blocks = sc.all('block')
            for b in all_blocks:
                if np.linalg.norm(b.center - coaster.center) < 0.05:
                    cube = b
                    break
        
        # Identify bottle. Typically the longest block or a cup.
        all_blocks = sc.all('block')
        bottle = None
        max_len = -1
        for b in all_blocks:
            # The bottle is lying on its side, so its length is significant.
            # Exclude the cube (usually 2-2.5cm) by length check.
            if b.length > max_len and b.length > 0.05:
                max_len = b.length
                bottle = b
        
        if bottle is None:
            bottle = sc.find('cup')
            
        if bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        cube_dest = place_aside(r, cube, dist=0.1)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # Use at='mid' to ensure we grasp the cube firmly.
        held_cube, why = pick_for(r, cube, cube_dest, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Prepare the bottle
    with step(r, 'prepare_bottle') as s:
        v_neck = find_neck_dir(bottle)
        s.note(v_neck=v_neck)
        
        # Target for the bottle: centered on coaster, standing upright.
        # We use a simple place_at for pick_for reachability, and handle orientation manually.
        bottle_dest = place_at(coaster.center, z=coaster.top)
        
    with step(r, 'pick_bottle') as s:
        # We use the coaster center as the place, but since we will reorient it 
        # to be vertical, we don't constrain the orientation in pick_for 
        # to avoid 'unreachable' errors caused by strict wrist angles.
        held, why = pick_for(r, bottle, bottle_dest)
        if held is None:
            return s.fail(why)

    with step(r, 'stand_up') as s:
        # Move to a neutral position over the coaster to perform the rotation.
        coaster_az = np.arctan2(coaster.center[1], coaster.center[0])
        neutral_xy = coaster.center
        # Lift slightly to ensure clearance.
        r.move_line(np.r_[neutral_xy, 0.15], topdown_R(coaster_az), T=1.5)
        
        # Calculate the necessary pitch for the neck to point UP.
        # The robot arm's vertical plane is defined by the base and the TCP.
        # Positive pitch (theta > 0) moves the end pointing TOWARDS the base UP.
        u_radial = np.array([np.cos(coaster_az), np.sin(coaster_az)])
        neck_radial = v_neck @ u_radial
        
        if neck_radial > 0:
            # Neck points away from base. To move it up, we need negative pitch.
            angle = -np.pi / 2
        else:
            # Neck points towards base. To move it up, we need positive pitch.
            angle = np.pi / 2
            
        s.note(reorient_angle=angle)
        # Reorient about the grip to make the bottle vertical.
        why = reorient(r, held, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)

    with step(r, 'place_bottle') as s:
        # Now that the bottle is vertical, place it on the coaster.
        # We reuse bottle_dest.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None
