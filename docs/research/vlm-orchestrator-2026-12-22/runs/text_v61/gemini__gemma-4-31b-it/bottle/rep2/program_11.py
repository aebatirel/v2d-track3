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
        # Coaster is a fixed round disc. It may be seen as a 'disc' or 'lid'
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # Cube is on the coaster. It's a block.
        cube = sc.find('block', near=coaster.center, within=0.05)
        if cube is None:
            # If coaster was seen as a lid, the cube might be the 'knob'.
            # But pick_for requires a Part. We look for any block on top of coaster.
            cube = sc.find('block', near=coaster.center, within=0.05, exclude=(coaster,))
            
        if cube is None:
            # Fallback: find any block near the coaster.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            cube = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(coaster.center)))
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # Pick high to ensure we grab the cube and not the coaster.
        held_cube, why = pick_for(r, cube, place_cube, at='top')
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
            
        # The bottle is lying on its side and is likely the longest block in the scene.
        blocks = sc.all(kind='block')
        # Exclude the coaster if it was identified as a block (though usually it's a disc/lid).
        candidate_blocks = [b for b in blocks if b != coaster]
        if not candidate_blocks:
            return s.fail('perception')
        bottle = max(candidate_blocks, key=lambda b: b.length)

        # Goal: Bottle standing upright on the coaster, neck up.
        # We use the coaster's center as the goal for the bottle's foot.
        az_coaster = math.atan2(coaster.center[1], coaster.center[0])
        dest = place_on(coaster, bottle, orient=('axis', az_coaster))
        
        # Pick the bottle for the destination.
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction from foot to neck.
        u_neck = get_neck_dir(bottle)
        
        # Calculate the reorient angle to stand the bottle neck-up.
        # We need to rotate the bottle's long axis from horizontal to vertical.
        tcp = r.tcp()
        u_arm = np.array([tcp[0], tcp[1]])
        u_arm /= np.linalg.norm(u_arm)
        
        dot = np.dot(u_neck, u_arm)
        
        # If neck points away from base, angle pi/2 rotates neck UP.
        # If neck points towards base, angle -pi/2 rotates neck UP.
        angle = math.pi / 2 if dot > 0 else -math.pi / 2
        
        # To avoid IK singularities or reachability issues at the edge of the workspace,
        # we perform the reorientation at a point closer to the arm's base and higher up.
        # Robot radius 0.15m, height 0.25m is generally a safe "sweet spot".
        to_pos = np.r_[0.15 * np.cos(az_coaster), 0.15 * np.sin(az_coaster), 0.25]
        
        # Use reorient to pivot the bottle into a vertical position.
        # Pivot about 'grip' (TCP) to keep the motion centered.
        why_reorient = reorient(r, held_bottle, angle=angle, pivot='grip', to=to_pos)
        if why_reorient:
            return s.fail(why_reorient)
        
        # Lower the now-vertical bottle onto the coaster.
        # put() handles the final approach and placement.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None

