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
    pts = np.array(part.P)[:, :2]
    center_xy = part.box.center
    
    # Project points onto the long axis to divide the bottle into two halves
    proj = np.dot(pts - center_xy, u)
    half1 = pts[proj > 0]
    half2 = pts[proj < 0]
    
    def get_width(p):
        if len(p) < 5:
            return 100.0
        # Vector perpendicular to the long axis u
        v = np.array([-u[1], u[0]])
        # Width is the span along the perpendicular axis
        proj_v = np.dot(p - np.mean(p, axis=0), v)
        return np.max(proj_v) - np.min(proj_v)
    
    w1 = get_width(half1)
    w2 = get_width(half2)
    
    # The narrower end is the neck.
    return u if w1 < w2 else -u

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        # Coaster is a round disc fixed to the table.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # Cube is sitting on the coaster.
        cube = sc.find('block', near=coaster.center, within=0.05)
        if cube is None:
            # Fallback: look for any block near the coaster.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            cube = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(coaster.center)))
            
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # Use 'auto' for a stable grip on the cube.
        held_cube, why = pick_for(r, cube, place_cube, at='auto')
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        # Refresh coaster in case of shift.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
            
        # The bottle is the longest block.
        blocks = sc.all(kind='block')
        candidate_blocks = [b for b in blocks if b != coaster]
        if not candidate_blocks:
            return s.fail('perception')
        bottle = max(candidate_blocks, key=lambda b: b.length)

        # To stand the bottle up, we must first align its long axis with the arm's radial axis.
        # This allows the wrist pitch (reorient) to tilt it vertically.
        az_arm = math.atan2(coaster.center[1], coaster.center[0])
        # The 'orient' goal ensures the bottle is aligned with the arm when picked.
        dest_align = place_on(coaster, bottle, orient=('axis', az_arm))
        
        held_bottle, why = pick_for(r, bottle, dest_align)
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction (from foot to neck).
        u_neck = get_neck_dir(bottle)
        u_arm = np.array([math.cos(az_arm), math.sin(az_arm)])
        dot = np.dot(u_neck, u_arm)
        
        # If the neck points away from the base (dot > 0), a positive pitch (towards base)
        # will tilt the far end (the neck) upwards.
        angle = math.pi / 2 if dot > 0 else -math.pi / 2
        
        # Reorient the bottle to be vertical. Pivot about the grip (TCP) for stability.
        why_reorient = reorient(r, held_bottle, angle=angle, pivot='grip')
        if why_reorient:
            return s.fail(why_reorient)
        
        # Now the bottle is vertical. The reference point (middle of bottle) is at the TCP.
        # To put the foot on the coaster, the TCP should be half the bottle's length above the coaster top.
        target_z = coaster.top + 0.5 * bottle.length
        final_place = place_at(coaster.center, z=target_z)
        
        # Use a linear move to reach the target XY, then a controlled lower.
        # We keep the current orientation (vertical).
        r.move_line(np.r_[coaster.center, target_z], r.tcp()[1:], T=2.0)
        
        # Lower the bottle until the foot touches the coaster.
        # 'lower' is used instead of 'put' to avoid resetting the tilt.
        why_lower = lower(r, held_bottle, final_place)
        if why_lower:
            return s.fail(why_lower)
            
        let_go(r, held_bottle)

    return None
