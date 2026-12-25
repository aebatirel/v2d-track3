from lib5 import *
import numpy as np

def find_neck_direction(part):
    """
    Determine the direction of the neck of the bottle.
    The neck is the narrower end of the bottle's long axis.
    """
    axis = part.axis
    if axis is None:
        # Fallback for parts without a defined axis, though bottle should have one
        return np.r_[1.0, 0.0]
    
    # Project all points onto the axis to split the part into two halves
    proj = np.array([np.dot(p - part.center, axis) for p in part.P])
    mid = 0
    group1 = [p for p, pr in zip(part.P, proj) if pr > mid]
    group2 = [p for p, pr in zip(part.P, proj) if pr < mid]
    
    def get_width(pts):
        # Width at the end is the median distance of points from the long axis
        if not pts:
            return float('inf')
        # distance from point p to line (center, axis): |(p-center) x axis|
        dists = [np.linalg.norm(np.cross(p - part.center, axis)) for p in pts]
        return np.median(dists)
    
    # The end with the smaller median width is the neck
    if get_width(group1) < get_width(group2):
        return axis
    else:
        return -axis

def run(r, sk, **options):
    # 1. Perception: find the coaster, cube, and bottle
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # The cube is a small block on the coaster
        cube = sc.find('block', near=coaster.center, within=0.05)
        if cube is None:
            return s.fail('perception')
        
        # The bottle is the larger block lying on its side
        bottle = sc.find('block', exclude=[cube])
        if bottle is None:
            return s.fail('perception')
    
    # 2. Remove the cube from the coaster
    with step(r, 'clear_coaster') as s:
        dest_cube = place_aside(r, cube, dist=0.1)
        if dest_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)
            
    # 3. Stand the bottle upright on the coaster
    # To stand the bottle "neck up", we need the foot to be at the bottom.
    # We'll align the bottle's long axis with the arm's vertical plane (base-hand plane),
    # then pitch the wrist to move the foot downwards.
    with step(r, 'stand_bottle') as s:
        # Target: centered on coaster, oriented along the base-to-coaster azimuth
        # to ensure the bottle's axis is in the arm's vertical plane.
        az_to_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        dest_bottle = place_on(coaster, bottle, orient=('axis', az_to_coaster))
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # Identify neck and foot directions
        neck_dir = find_neck_direction(bottle)
        foot_dir = -neck_dir
        
        # Check if the foot is pointing away from the base (relative to bottle center)
        v_base_bottle = bottle.center
        foot_is_away = np.dot(foot_dir, v_base_bottle) > 0
        
        # If the foot is away from the base, a positive pitch (pi/2) rotates the
        # end away from the base downwards. If it's towards the base, we use -pi/2.
        angle = np.pi/2 if foot_is_away else -np.pi/2
        
        # Reorient the bottle to be vertical (foot down, neck up)
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # Put the standing bottle on the coaster
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)
            
    return None

