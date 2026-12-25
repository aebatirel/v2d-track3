from lib61 import *
import numpy as np
import math

def wrap(a):
    """Wrap angle to [-pi, pi)."""
    return (a + math.pi) % (2 * math.pi) - math.pi

def get_neck_dir(part):
    """
    Identifies the direction of the neck of the bottle (from foot to neck).
    The bottle is a 'block'. Its long axis is part.box.u.
    """
    if not hasattr(part, 'box') or part.box is None:
        return np.array([1.0, 0.0])
    
    u = part.box.u
    pts = np.array(part.P)
    pts_xy = pts[:, :2]
    center_xy = part.box.center
    diffs = pts_xy - center_xy
    proj = np.dot(diffs, u)
    
    # Separate points into two halves along the long axis
    end1_pts = pts_xy[proj > 0]
    end2_pts = pts_xy[proj < 0]
    
    def get_width(p):
        if len(p) < 5:
            return 100.0
        # Vector perpendicular to the long axis
        v = np.array([-u[1], u[0]])
        widths = np.dot(p - np.mean(p, axis=0), v)
        return np.max(widths) - np.min(widths)
    
    w1 = get_width(end1_pts)
    w2 = get_width(end2_pts)
    
    # The narrower end is the neck.
    return u if w1 < w2 else -u

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        # Coaster is either a 'disc' or seen as a 'lid' because the cube is on it.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # Identify the cube. If coaster is a lid, the cube is the knob (the part itself is the lid).
        if coaster.kind == 'lid':
            cube = coaster
        else:
            # Find the block closest to the coaster center.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            cube = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(coaster.center)))
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # Use at='mid' for robustness. If cube is the 'lid', pick_for handles the knob.
        held_cube, why = pick_for(r, cube, place_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        # Coaster may have changed kind from 'lid' to 'disc' now that cube is gone.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
            
        # Bottle is the block with the longest length.
        blocks = sc.all(kind='block')
        # Exclude coaster if it's seen as a block (though usually disc/lid).
        blocks = [b for b in blocks if b != coaster]
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)

        # Target: coaster centre.
        dest = place_on(coaster, bottle)
        
        # Get neck direction from foot to neck.
        u_neck = get_neck_dir(bottle)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # We want the bottle's neck to point away from the base so a wrist pitch 
        # can stand it upright on its foot.
        az_base_to_coaster = math.atan2(dest.xy[1], dest.xy[0])
        
        # Calculate the target TCP rotation to align the bottle axis with the base-coaster line.
        # Since we hold the bottle across the short axis, the bottle's long axis is aligned 
        # with the arm's radial direction if we use topdown_R(az + pi/2).
        final_R = topdown_R(az_base_to_coaster + math.pi/2)
        
        # Move to a safe height over the coaster and align the axis.
        # We want the neck to be the far end (away from the base).
        r.move_line(np.r_[dest.xy, dest.z + 0.1], final_R, T=1.5)
        
        # Based on SO-101 kinematics, to stand a part held radially, 
        # a positive angle usually tilts the far end up.
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            return s.fail(why_reorient)
        
        # Put the bottle down on the coaster.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None
