from lib61 import *
import numpy as np
import math

def get_neck_dir(part):
    """
    Identifies the direction of the neck of the bottle (from foot to neck).
    The bottle is a 'block'. Its long axis is part.box.u.
    """
    u = part.box.u
    pts = np.array(part.P)
    # Project the xy coordinates of the points onto the long axis u
    pts_xy = pts[:, :2]
    center_xy = part.box.center
    diffs = pts_xy - center_xy
    proj = np.dot(diffs, u)
    
    # Separate points into two halves along the long axis
    end1_pts = pts_xy[proj > 0]
    end2_pts = pts_xy[proj < 0]
    
    def get_width(p):
        if len(p) < 5:
            return 100.0 # Large value if not enough points
        # Width is the spread perpendicular to the long axis u
        v = np.array([-u[1], u[0]])
        widths = np.dot(p - np.mean(p, axis=0), v)
        return np.max(widths) - np.min(widths)
    
    w1 = get_width(end1_pts)
    w2 = get_width(end2_pts)
    
    # The narrower end is the neck. If end1 is narrower, u points to the neck.
    return u if w1 < w2 else -u

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        # Coaster is either a 'disc' or seen as a 'lid' because the cube is on it.
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # The cube is either a separate block or the 'knob' of the lid.
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None and coaster.kind == 'lid':
            # Treat the coaster as the object to pick if it's seen as a lid.
            # pick_for on a lid targets the knob.
            cube = coaster
        
        if cube is None:
            return s.fail('perception')
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # Use at='mid' to grasp the cube more securely.
        held_cube, why = pick_for(r, cube, place_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # Update scene to get fresh positions and ensure cube is gone.
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        # The bottle is the largest block remaining.
        bottle_body = sc.find('block', exclude=[coaster])
        if coaster is None or bottle_body is None:
            return s.fail('perception')

        # The target is the coaster center.
        dest = place_on(coaster, bottle_body)
        
        held_bottle, why = pick_for(r, bottle_body, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # To stand the bottle upright neck-up:
        # 1. Determine the neck's current direction.
        # 2. Rotate the held bottle so the neck points away from the robot base.
        # 3. Pitch the wrist (reorient) to lift the neck up.
        
        u_neck = get_neck_dir(bottle_body)
        az_neck = math.atan2(u_neck[1], u_neck[0])
        
        # Azimuth from base (0,0) to the coaster.
        az_base_to_coaster = math.atan2(coaster.center[1], coaster.center[0])
        
        # We want the bottle's axis to align with az_base_to_coaster (pointing away from base).
        # The TCP rotation for the SO-101 to hold a part along azimuth 'az' 
        # is usually topdown_R(az + pi/2) (jaws across the axis).
        target_tcp_R = topdown_R(az_base_to_coaster + math.pi/2)
        
        # Move to the center of the coaster and rotate the bottle.
        r.move_line(dest.xy, target_tcp_R, T=1.5)
        
        # Pitch the wrist by pi/2. Since the neck points away from the base, 
        # a positive pitch (top towards base) will rotate the neck upwards.
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            return s.fail(why_reorient)
        
        # Put the bottle down on the coaster.
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None

