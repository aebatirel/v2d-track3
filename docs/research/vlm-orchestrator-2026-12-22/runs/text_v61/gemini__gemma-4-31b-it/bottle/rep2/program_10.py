from lib61 import *
import numpy as np
import math

def get_neck_dir(part):
    """
    Identifies the direction from the foot to the neck of the bottle.
    The bottle is seen as a 'block'. Its long axis is part.box.u.
    """
    if not hasattr(part, 'box') or part.box is None:
        return np.array([1.0, 0.0])
    
    u = part.box.u
    pts = np.array(part.P)
    pts_xy = pts[:, :2]
    center_xy = part.box.center
    diffs = pts_xy - center_xy
    proj = np.dot(diffs, u)
    
    # Separate points into two halves along the long axis to find the narrower end
    end1_pts = pts_xy[proj > 0]
    end2_pts = pts_xy[proj < 0]
    
    def get_width(p):
        if len(p) < 5:
            return 100.0
        # Vector perpendicular to the long axis u
        v = np.array([-u[1], u[0]])
        # Project points onto the width axis and find the span
        proj_v = np.dot(p - np.mean(p, axis=0), v)
        return np.max(proj_v) - np.min(proj_v)
    
    w1 = get_width(end1_pts)
    w2 = get_width(end2_pts)
    
    # The narrower end is the neck.
    return u if w1 < w2 else -u

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        # Coaster is a fixed disc. It may be seen as a 'disc' or 'lid' (if cube is on it).
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # Cube is on the coaster.
        cube = sc.find('block', near=coaster.center, within=0.05)
        if cube is None and coaster.kind == 'lid':
            cube = coaster
        
        if cube is None:
            return s.fail('perception')
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # Pick high to ensure we grab the cube and not the coaster if they are merged.
        held_cube, why = pick_for(r, cube, place_cube, at='top', pads_above=0.02)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
            
        # The bottle is the longest block in the scene.
        blocks = sc.all(kind='block')
        blocks = [b for b in blocks if b != coaster]
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)

        # Goal: Bottle standing upright on the coaster, neck up.
        az_coaster = math.atan2(coaster.center[1], coaster.center[0])
        dest = place_on(coaster, bottle, orient=('axis', az_coaster))
        
        # Identify the neck direction from foot to neck.
        u_neck = get_neck_dir(bottle)
        
        # Pick the bottle for the destination.
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # Calculate the reorient angle to stand the bottle neck-up.
        # The bottle is picked horizontally.
        # we need to pitch the wrist by 90 degrees (pi/2).
        # reorient angle > 0: far end (relative to arm base) lifts, near end drops.
        # reorient angle < 0: near end lifts, far end drops.
        
        tcp = r.tcp()
        u_arm = np.array([tcp[0], tcp[1]])
        u_arm /= np.linalg.norm(u_arm)
        
        dot = np.dot(u_neck, u_arm)
        
        # If neck is pointing away (dot > 0), we need the far end to lift -> angle > 0.
        # If neck is pointing towards base (dot < 0), we need the near end to lift -> angle < 0.
        if dot > 0:
            angle = math.pi / 2
        else:
            angle = -math.pi / 2
        
        # Move to a safe "sweet spot" for IK flexibility during rotation.
        # Radius 0.16m, height 0.20m is generally reachable and flexible for the wrist.
        to_pos = np.r_[0.16 * np.cos(az_coaster), 0.16 * np.sin(az_coaster), 0.20]
        
        # First, lift clear of the table before rotating.
        r.move_line(np.r_[dest.xy, 0.20], topdown_R(az_coaster), T=1.0)
        
        why_reorient = reorient(r, held_bottle, angle=angle, pivot='grip', to=to_pos)
        if why_reorient:
            return s.fail(why_reorient)
        
        # Lower the now-vertical bottle onto the coaster.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None

