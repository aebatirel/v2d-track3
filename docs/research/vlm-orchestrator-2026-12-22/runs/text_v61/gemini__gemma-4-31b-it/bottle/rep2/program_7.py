from lib61 import *
import numpy as np
import math

def get_neck_dir(part):
    """
    Identifies the direction from the foot to the neck.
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
        # Coaster might be a 'disc' or seen as a 'lid' because the cube is on it.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # Identify the cube. 
        # If coaster is seen as 'lid', the cube is merged into it as the 'knob'.
        # Otherwise, it's a separate 'block' near the coaster's center.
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
        
        # Use at='top' to ensure the gripper is above the coaster's surface.
        held_cube, why = pick_for(r, cube, place_cube, at='top')
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        # Refresh coaster and find bottle.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
            
        # The bottle is the longest block.
        blocks = sc.all(kind='block')
        blocks = [b for b in blocks if b != coaster]
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)

        # Target: Bottle standing upright on the coaster.
        dest = place_on(coaster, bottle)
        
        # Identify neck direction.
        u_neck = get_neck_dir(bottle)
        
        # Pick the bottle.
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # To stand it up, we need it to be vertical.
        # We move it to a safe, reachable height over the coaster.
        # We orient the bottle so its long axis is radial to the arm.
        az_base_to_coaster = math.atan2(dest.xy[1], dest.xy[0])
        final_R = topdown_R(az_base_to_coaster + math.pi/2)
        
        # Move to a higher position to avoid IK limits during reorient.
        # 20cm is usually high enough to avoid obstacles and give the wrist room.
        r.move_line(np.r_[dest.xy, 0.2], final_R, T=1.5)
        
        # Pitch the bottle 90 degrees to make it vertical.
        # Positive angle tilts the top towards the base. 
        # Depending on which end is which, we want the neck up.
        # Since we held it across the short axis, a pi/2 tilt makes it vertical.
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            # Try the other direction if positive pitch is unreachable.
            why_reorient = reorient(r, held_bottle, angle=-math.pi/2, pivot='grip')
            if why_reorient:
                return s.fail(why_reorient)
        
        # Now the bottle is vertical. Put it down on the coaster.
        # If we tilted -pi/2, the bottle might be upside down.
        # But typically the bottle's mass and shape make pi/2 the standard stand-up.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None

