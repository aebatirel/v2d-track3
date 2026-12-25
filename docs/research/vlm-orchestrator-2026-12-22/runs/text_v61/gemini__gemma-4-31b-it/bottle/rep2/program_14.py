from lib61 import *
import numpy as np
import math

def get_neck_dir(part):
    """
    Identifies the direction from the foot to the neck of the bottle.
    The bottle is usually seen as a 'block' or 'cup'.
    """
    if not hasattr(part, 'box') or part.box is None:
        # For cups, the axis might not be in a 'box' record. 
        # Use length/width as a fallback.
        return np.array([1.0, 0.0])
    
    u = part.box.u
    pts = np.array(part.P)[:, :2]
    center = part.box.center
    
    # Project points onto the long axis u to divide the bottle into two halves
    proj = np.dot(pts - center, u)
    half_pos = pts[proj > 0]
    half_neg = pts[proj < 0]
    
    def get_width(p):
        if len(p) < 10:
            return 100.0
        # Vector perpendicular to the long axis u
        v = np.array([-u[1], u[0]])
        # Width is the span along the perpendicular axis
        proj_v = np.dot(p - center, v)
        return np.max(proj_v) - np.min(proj_v)
    
    w_pos = get_width(half_pos)
    w_neg = get_width(half_neg)
    
    # The narrower end is the neck.
    return u if w_pos < w_neg else -u

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        # Coaster is a flat round disc fixed to the table.
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # Cube is sitting on the coaster.
        cube = sc.find('block', near=coaster.center, within=0.05)
        if cube is None:
            # Find the closest block to the coaster.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            cube = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(coaster.center)))
            
    # 2. Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        place_cube = place_aside(r, cube)
        if place_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, place_cube, at='auto')
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, place_cube)
        if why_put:
            return s.fail(why_put)
            
    # 3. Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        # Refresh coaster and find the bottle.
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # The bottle is the longest block or cup.
        parts = sc.all()
        candidates = [p for p in parts if p.kind in ('block', 'cup')]
        if not candidates:
            return s.fail('perception')
        bottle = max(candidates, key=lambda p: p.length)

        # To stand the bottle up using wrist pitch (reorient), the bottle's long axis
        # should be aligned with the arm's radial axis for maximum reachability.
        az_coaster = math.atan2(coaster.center[1], coaster.center[0])
        
        # We use a dummy destination to get a grasp aligned with the arm's radius.
        # This ensures pick_for chooses an azimuth square to the bottle's long axis.
        dest_align = place_at(coaster.center, z=0.05, orient=('axis', az_coaster))
        
        held_bottle, why = pick_for(r, bottle, dest_align)
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction (from foot to neck).
        u_neck = get_neck_dir(bottle)
        u_arm = np.array([math.cos(az_coaster), math.sin(az_coaster)])
        dot = np.dot(u_neck, u_arm)
        
        # Pitch angle for reorient:
        # If neck points away from base (dot > 0), a positive pitch (towards base)
        # lifts the distal end (neck) and lowers the proximal end (foot).
        # If neck points towards base (dot < 0), a negative pitch lifts the proximal end.
        angle = math.pi / 2 if dot > 0 else -math.pi / 2
        
        # Reorient the bottle to be vertical.
        # Pivot about the grip (TCP) to maintain control.
        why_reorient = reorient(r, held_bottle, angle=angle, pivot='grip', keep_above=0.01)
        if why_reorient:
            return s.fail(why_reorient)
        
        # The bottle is now vertical. The reference point for a vertical part
        # is its foot. We place this point on the coaster top.
        final_place = place_at(coaster.center, z=coaster.top, orient=None)
        
        # Put the bottle down. put() handles the carry, checks holding, 
        # lowers it, and releases.
        why_put = put(r, held_bottle, final_place)
        if why_put:
            return s.fail(why_put)

    return None
