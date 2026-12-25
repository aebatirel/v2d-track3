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
        # Goal: bottle on coaster
        place_bottle = place_on(coaster, bottle)
        
        # Pick the bottle
        held_bottle, why = pick_for(r, bottle, place_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction to ensure it's stood up neck-up
        neck_dir = get_neck_dir(bottle)
        
        # Calculate the azimuth of the coaster from the robot base
        coaster_az = math.atan2(coaster.center[1], coaster.center[0])
        
        # We want the foot (opposite of neck_dir) to be pointing towards the base
        # So we want neck_dir to point away from the base (az = coaster_az + pi)
        u = bottle.box.u
        # if neck_dir is u, turn bottle.axis to coaster_az + pi
        # if neck_dir is -u, turn bottle.axis to coaster_az
        target_az = coaster_az + math.pi if np.dot(neck_dir, u) > 0 else coaster_az
        
        # Align the bottle's axis with the radial plane
        # Note: turn_to applies a turn to a held part
        try:
            turn_to(r, held_bottle, feature='axis', az=target_az)
        except Exception as e:
            # If turn_to fails for some reason, we try to continue
            s.note(f"turn_to failed: {e}")

        # Now reorient the bottle to be vertical.
        # Angle pi/2 pitches the hand so the part becomes vertical.
        # Because the foot is pointing towards the base and we pitch 'towards the base',
        # the foot should end up at the bottom.
        why_reorient = reorient(r, held_bottle, angle=math.pi/2, pivot='grip')
        if why_reorient:
            return s.fail(why_reorient)
        
        # Place the bottle on the coaster
        why_put = put(r, held_bottle, place_bottle)
        if why_put:
            return s.fail(why_put)

    return None

