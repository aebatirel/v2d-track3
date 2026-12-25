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
        
        # Identify coaster. It can be a disc or a 'lid' (if the cube is on it).
        coaster = sc.find('disc')
        lid_part = sc.find('lid')
        
        if coaster is None and lid_part is not None:
            coaster = lid_part
        
        if coaster is None:
            return s.fail('perception')
        
        # Identify cube. 
        # If coaster is a 'lid', the lid identity covers the knob (cube).
        # Otherwise, look for a block near the coaster.
        cube = None
        if coaster == lid_part:
            cube = lid_part
        else:
            cube = sc.find('block', near=coaster, within=0.05)
            
        if cube is None:
            # Fallback: any block near the coaster.
            for b in sc.all('block'):
                if np.linalg.norm(b.center - coaster.center) < 0.05:
                    cube = b
                    break
        
        if cube is None:
            # If coaster is a lid but cube was not explicitly found,
            # we can't proceed without the cube identity.
            if coaster == lid_part:
                cube = lid_part
            else:
                return s.fail('perception')
        
        # Identify bottle. The longest block or a cup.
        all_blocks = sc.all('block')
        bottle = None
        max_len = -1
        for b in all_blocks:
            # The bottle is lying on its side, length is significant.
            # Cube is usually 2-2.5cm.
            if b.length > max_len and b.length > 0.05:
                max_len = b.length
                bottle = b
        
        if bottle is None:
            bottle = sc.find('cup')
            
        if bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        cube_dest = place_aside(r, cube, dist=0.15)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # Grab the cube. Use at='mid' for stability.
        held_cube, why = pick_for(r, cube, cube_dest, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Pick the bottle
    with step(r, 'pick_bottle') as s:
        # Determine the neck direction.
        v_neck = find_neck_dir(bottle)
        s.note(v_neck=v_neck)
        
        # The final target is the coaster center.
        # Use a higher hover to avoid 'unreachable' during carry.
        bottle_dest = place_at(coaster.center, z=coaster.top, hover=0.15)
        
        # Use at='mid' to grab the bottle's body.
        held, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held is None:
            return s.fail(why)

    # Phase 4: Stand the bottle upright
    with step(r, 'stand_up') as s:
        # To use reorient (which pitches about the arm's radial axis),
        # the bottle's long axis must be in the arm's vertical plane.
        # We align the bottle's neck vector with the radial vector.
        
        # Move to a position where the arm's radial vector is aligned with v_neck.
        # We can use r.move_line to change the arm's azimuth.
        coaster_az = np.arctan2(coaster.center[1], coaster.center[0])
        u_radial = np.array([np.cos(coaster_az), np.sin(coaster_az)])
        
        # Check if v_neck points away from or towards the base.
        neck_radial = v_neck @ u_radial
        
        # We want the bottle's neck to point UP.
        # reorient(angle) where positive angle turns the part's top towards the base.
        # If v_neck is aligned with u_radial (points away), then pitching the wrist
        # 'down' (negative angle) will move the neck from radial to vertical.
        # Let's be more explicit:
        # 1. Move to a pose where v_neck is radial.
        # 2. Pitch by pi/2.
        
        if neck_radial > 0:
            # v_neck points away from base. To make it vertical (neck up), 
            # we need to rotate it -90 degrees about the pitch axis.
            angle = -np.pi / 2
        else:
            # v_neck points towards base. To make it vertical (neck up),
            # we need to rotate it +90 degrees.
            angle = np.pi / 2
            
        s.note(reorient_angle=angle)
        
        # Reorient the bottle. We use pivot='grip' to keep the center stable.
        # We keep the bottom of the bottle above the table during rotation.
        why = reorient(r, held, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)

    # Phase 5: Place the bottle on the coaster
    with step(r, 'place_bottle') as s:
        # The bottle is now vertical. Put it on the coaster.
        # The reference point (underside/foot) goes to the coaster center.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None
