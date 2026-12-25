from lib61 import *
import numpy as np
import math

def get_neck_dir(part):
    """
    Identifies the direction from the foot to the neck of the bottle.
    The bottle is typically seen as a 'block' when lying on its side.
    """
    if not hasattr(part, 'box') or part.box is None:
        # Fallback: assume the axis provided by the library is the long axis
        return part.axis if hasattr(part, 'axis') else np.array([1.0, 0.0])
    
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
    # 1. Initial Perception and Clearing the Cube
    with step(r, 'clear_cube') as s:
        sc = see(r)
        coaster = sc.find('disc')
        lid = sc.find('lid')
        
        if coaster:
            # Cube is a separate block on the coaster
            cube = sc.find('block', near=coaster.center, within=0.05)
            if cube is None:
                # Fallback: find any block near the coaster
                blocks = sc.all(kind='block')
                if not blocks:
                    return s.fail('perception')
                cube = min(blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(coaster.center)))
            
            dest_cube = place_aside(r, cube)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
            
            why_put = put(r, held_cube, dest_cube)
            if why_put:
                return s.fail(why_put)
                
        elif lid:
            # Cube and coaster are seen as one 'lid' (knob + plate).
            # Picking the 'lid' will grasp the knob (the cube).
            dest_cube = place_aside(r, lid)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, lid, dest_cube)
            if held_cube is None:
                return s.fail(why)
            
            # Putting it aside will leave the plate (coaster) on the table.
            why_put = put(r, held_cube, dest_cube)
            if why_put:
                return s.fail(why_put)
        else:
            return s.fail('perception')

    # 2. Stand the Bottle on the Coaster
    with step(r, 'stand_bottle') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # The bottle is the longest block or cup on the table.
        candidates = sc.all(kind='block') + sc.all(kind='cup')
        if not candidates:
            return s.fail('perception')
        bottle = max(candidates, key=lambda p: p.length)

        # Align the bottle with the arm's radial axis for reorient stability.
        az_coaster = math.atan2(coaster.center[1], coaster.center[0])
        u_radial = np.array([math.cos(az_coaster), math.sin(az_coaster)])
        
        # Use a dummy destination to ensure a grasp square to the long axis and radial alignment.
        dest_align = place_at(coaster.center, orient=('axis', az_coaster))
        
        held_bottle, why = pick_for(r, bottle, dest_align)
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction (from foot to neck).
        u_neck = get_neck_dir(bottle)
        dot = np.dot(u_neck, u_radial)
        
        # determine pitch angle:
        # If neck points away from base (dot > 0), positive pitch lifts the neck
        # and lowers the foot (which is closer to the base).
        # If neck points towards base (dot < 0), negative pitch lifts the neck.
        angle = math.pi / 2 if dot > 0 else -math.pi / 2
        
        # Reorient the bottle to be vertical.
        why_reorient = reorient(r, held_bottle, angle=angle, pivot='grip', keep_above=0.01)
        if why_reorient:
            return s.fail(why_reorient)
        
        # The reference point for a vertical bottle is the foot.
        # Place the foot precisely on the coaster's top.
        final_place = place_at(coaster.center, z=coaster.top, orient=None)
        
        why_put = put(r, held_bottle, final_place)
        if why_put:
            return s.fail(why_put)

    return None

