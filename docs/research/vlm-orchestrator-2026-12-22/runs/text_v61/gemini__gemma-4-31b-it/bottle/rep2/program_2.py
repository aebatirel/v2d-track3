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
    # Separate points into two halves along the long axis
    end1 = [p for p in part.P if np.dot(p - center, u) > 0]
    end2 = [p for p in part.P if np.dot(p - center, u) < 0]
    
    def get_width(pts):
        if not pts or len(pts) < 5:
            return float('inf')
        pts = np.array(pts)
        # Project points onto the plane perpendicular to the long axis u
        proj = pts - np.outer(np.dot(pts, u), u)
        # Use the maximum distance from the center (approximate radius)
        return np.max(np.linalg.norm(proj, axis=1))
    
    w1 = get_width(end1)
    w2 = get_width(end2)
    
    # The narrower end is the neck
    if w1 < w2:
        return u
    else:
        return -u

def run(r, sk, **options):
    # 1. Perception
    with step(r, 'look') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # The cube is the block on or near the coaster
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None:
            return s.fail('perception')
        
        # The bottle is the other block (longer)
        bottle = sc.find('block', exclude=[cube])
        if bottle is None:
            return s.fail('perception')
    
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, place_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # We need to stand the bottle neck-up.
        # Strategy:
        # 1. Determine the neck direction.
        # 2. Align the bottle so the neck points towards the base.
        # 3. Reorient by pi/2 (pitching the wrist).
        # 4. This makes the neck point UP and the foot point DOWN.
        
        neck_dir = get_neck_dir(bottle)
        u_axis = bottle.box.u
        
        # Azimuth of the coaster from robot base
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        
        # Target azimuth for the long axis (u_axis) so that neck_dir is aligned 
        # with (coaster_az + pi) [pointing towards the base].
        if np.dot(neck_dir, u_axis) > 0:
            target_az = coaster_az + math.pi
        else:
            target_az = coaster_az
            
        # Create a Place on the coaster with the orientation goal for the long axis.
        # The library will handle the turn during the 'put' carry.
        place_bottle = place_on(coaster, bottle, orient=('axis', target_az))
        
        # Pick the bottle
        held_bottle, why = pick_for(r, bottle, place_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Now that we have the bottle, we must reorient it to be vertical.
        # Note: reorient should happen when the part is lifted.
        # We do it before 'put' because 'put' will handle the final azimuth turn.
        # a positive pi/2 angle pitches the hand horizontal, pointing away from base.
        # If the neck was pointing towards the base (target_az = coaster_az + pi),
        # pitching to pi/2 will make the neck point UP.
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            return s.fail(why_reorient)
        
        # Put the bottle on the coaster. 
        # The 'put' helper will perform the turn to target_az (though the bottle is vertical now,
        # it just rotates it) and then lower it.
        why_put = put(r, held_bottle, place_bottle)
        if why_put:
            return s.fail(why_put)

    return None

