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
        
        # Identify the cube. If coaster is a lid, the cube is the knob.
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
        
        # Use at='top' to target the cube specifically, especially if it's the knob of a 'lid'.
        held_cube, why = pick_for(r, cube, place_cube, at='top')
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
        # Bottle is the block with the longest length.
        blocks = sc.all(kind='block', exclude=[coaster])
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)

        # Target: coaster centre.
        dest = place_on(coaster, bottle)
        
        # Get neck direction before picking.
        u_neck = get_neck_dir(bottle)
        az_neck_initial = math.atan2(u_neck[1], u_neck[0])
        
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # We want the bottle's neck to point away from the base so reorient(pi/2) lifts it.
        az_base_to_coaster = math.atan2(coaster.center[1], coaster.center[0])
        
        # Current azimuth of the neck after pick_for carry.
        # pick_for apply a turn relative to the part's coordinate system.
        az_neck_current = wrap(az_neck_initial + held_bottle.plan.info.get('turn', 0.0))
        
        # Calculate rotation to align neck with az_base_to_coaster.
        # TCP Rotation for axis 'az' is topdown_R(az + pi/2).
        final_R = topdown_R(az_base_to_coaster + math.pi/2)
        
        # We need to ensure the neck actually points away. 
        # If the current orientation is closer to (az_base_to_coaster + pi), flip it.
        diff = wrap(az_base_to_coaster - az_neck_current)
        if abs(diff) > math.pi/2:
            final_R = topdown_R(az_base_to_coaster + math.pi/2 + math.pi)
        
        # Move to coaster and align. Use a height safe for reorientation.
        r.move_line(np.r_[dest.xy, dest.z + 0.1], final_R, T=1.5)
        
        # Pitch the wrist by pi/2. The end furthest from the base (the neck) goes up.
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            return s.fail(why_reorient)
        
        # Put the bottle down on the coaster.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None

