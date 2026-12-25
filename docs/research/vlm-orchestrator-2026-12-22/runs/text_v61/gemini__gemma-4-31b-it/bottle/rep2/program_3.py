from lib61 import *
import numpy as np
import math

def get_neck_dir(part):
    """
    Identifies the direction of the neck of the bottle.
    The bottle is a 'block'. Its long axis is part.box.u.
    The neck is narrower than the body, so it will have a smaller point spread.
    """
    u = part.box.u
    center = part.box.center
    pts = np.array(part.P)
    diffs = pts - center
    proj = np.dot(diffs, u)
    
    # Separate points into two halves along the long axis
    end1_pts = pts[proj > 0]
    end2_pts = pts[proj < 0]
    
    def get_width(pts):
        if len(pts) < 5:
            return float('inf')
        # Project points onto the plane perpendicular to the long axis u
        # Use the distance from the local center
        local_pts = pts - np.mean(pts, axis=0)
        perp_pts = local_pts - np.outer(np.dot(local_pts, u), u)
        return np.max(np.linalg.norm(perp_pts, axis=1))
    
    w1 = get_width(end1_pts)
    w2 = get_width(end2_pts)
    
    # The narrower end is the neck
    if w1 < w2:
        return u
    else:
        return -u

def run(r, sk, **options):
    # 1. Perception
    with step(r, 'look') as s:
        sc = see(r)
        # Coaster might be seen as a 'disc' (if cube is gone) or 'lid' (if cube is on it)
        # The feedback showed that coaster+cube is often seen as a 'lid'
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
        
        # The cube is either a separate block or the 'knob' of the lid (coaster)
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None and coaster.kind == 'lid':
            # If the coaster+cube is a lid, picking the lid by its knob lifts the cube
            cube = coaster
        
        if cube is None:
            return s.fail('perception')
        
        # The bottle is the largest remaining block
        bottle = sc.find('block', exclude=[cube, coaster])
        if bottle is None:
            return s.fail('perception')
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        # pick_for will grasp the lid by its knob if cube is the lid
        held_cube, why = pick_for(r, cube, place_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # Update scene to get fresh positions after clearing the cube
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        bottle = sc.find('block', exclude=[coaster])
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Identify the bottle's neck direction
        neck_dir = get_neck_dir(bottle)
        u_axis = bottle.box.u
        
        # Target azimuth for the bottle's neck: point it towards the robot base
        # This allows us to pitch the wrist to stand the bottle up neck-first.
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        target_az = coaster_az + math.pi
        
        # Create a target place on the coaster
        dest = place_on(coaster, bottle, orient=('axis', target_az))
        
        held_bottle, why = pick_for(r, bottle, dest)
        if held_bottle is None:
            return s.fail(why)
        
        # To ensure the bottle stands upright neck-up:
        # 1. Turn the held bottle so the neck points towards the base.
        # 2. Reorient (pitch) the wrist by pi/2 to stand the bottle up.
        
        # Calculate which way to turn the TCP so neck_dir aligns with target_az
        if np.dot(neck_dir, u_axis) > 0:
            turn_az = target_az
        else:
            turn_az = target_az + math.pi
            
        # Manually turn the held part by moving the TCP
        r.move_line(held_bottle.where(r), topdown_R(turn_az), T=1.0)
        
        # Pitch the wrist to stand the bottle up (positive angle rotates top towards base)
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            return s.fail(why_reorient)
        
        # Place the bottle on the coaster
        why_put = put(r, held_bottle, dest)
        if why_put:
            return s.fail(why_put)

    return None

