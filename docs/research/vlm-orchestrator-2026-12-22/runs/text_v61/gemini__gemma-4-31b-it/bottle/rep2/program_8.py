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
        # If the cube was merged into the coaster as a 'lid', the 'lid' part itself
        # can be picked by its knob (the cube).
        if cube is None and coaster.kind == 'lid':
            cube = coaster
        
        if cube is None:
            return s.fail('perception')
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # 'mid' is usually safer for blocks. If cube is 'lid', 'mid' targets the knob.
        held_cube, why = pick_for(r, cube, place_cube, at='mid')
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
        
        # Use the neck direction to ensure we stand it up correctly.
        u_neck = get_neck_dir(bottle)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # To stand the bottle up using reorient, its long axis must be in the arm's
        # vertical plane (radial to the base). We align the TCP azimuth so that the
        # bottle's axis is along az_coaster and the neck points away from the base.
        dot = np.dot(u_neck, np.r_[math.cos(az_coaster), math.sin(az_coaster)])
        # If dot > 0, neck points along az_coaster. TCP should be perpendicular to that.
        tcp_az = az_coaster + (math.pi/2 if dot > 0 else -math.pi/2)
        
        # Move to a height that avoids the coaster and provides IK room for the tilt.
        r.move_line(np.r_[dest.xy, 0.15], topdown_R(tcp_az), T=1.0)
        
        # Pitch the wrist to bring the bottle from horizontal to vertical.
        # Positive angle tilts the 'front' (near base) down, 'back' (away from base) up.
        # Since we aligned the neck to point away from the base, pi/2 puts neck up.
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            # Fallback: if the bottle's geometry/grasp prevents pi/2, try -pi/2 (though less likely to be neck-up).
            why_reorient = reorient(r, held_bottle, angle=-math.pi/2, pivot='grip')
            if why_reorient:
                return s.fail(why_reorient)
        
        # Lower the now-vertical bottle onto the coaster.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None

