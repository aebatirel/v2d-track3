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
        
        # Cube is on the coaster. Try to find a block near the coaster.
        cube = sc.find('block', near=coaster.center, within=0.05)
        # If the cube was merged into the coaster as a 'lid', we treat the lid as the target
        # but we will pick it using 'top' to target the knob.
        if cube is None and coaster.kind == 'lid':
            cube = coaster
        
        if cube is None:
            return s.fail('perception')
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # Use 'top' and a high pads_above to ensure we grab the cube (knob) and not the coaster.
        # This is critical if the cube was seen as part of a 'lid'.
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
        # Orientation goal is slightly arbitrary for a round bottle, but axis alignment helps.
        az_coaster = math.atan2(coaster.center[1], coaster.center[0])
        dest = place_on(coaster, bottle, orient=('axis', az_coaster))
        
        # Use the neck direction to ensure we stand it up correctly.
        u_neck = get_neck_dir(bottle)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # Determine the correct reorient angle to get the neck up.
        # The arm's current azimuth is roughly the vector from base to TCP.
        tcp = r.tcp()
        u_arm = np.array([tcp[0], tcp[1]])
        u_arm /= np.linalg.norm(u_arm)
        
        # dot > 0: neck points away from base; dot < 0: neck points towards base.
        dot = np.dot(u_neck, u_arm)
        
        # Based on reorient logic:
        # angle > 0 pitches the wrist "down", lifting the NEAR end of the part.
        # angle < 0 pitches the wrist "up", lifting the FAR end of the part.
        if dot < 0: # Neck is near
            angle = math.pi / 2
        else: # Neck is far
            angle = -math.pi / 2
        
        # To avoid IK failures (unreachable), move the part closer to the arm's base during the turn.
        # a factor of 0.8 is usually enough to move the TCP into a more flexible region.
        to_pos = np.r_[dest.xy * 0.8, 0.15]
        
        # First, lift the bottle to a safe height to provide room for the tilt.
        r.move_line(np.r_[dest.xy, 0.15], topdown_R(az_coaster), T=1.0)
        
        why_reorient = reorient(r, held_bottle, angle=angle, pivot='grip', to=to_pos)
        if why_reorient:
            return s.fail(why_reorient)
        
        # Lower the now-vertical bottle onto the coaster.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None
