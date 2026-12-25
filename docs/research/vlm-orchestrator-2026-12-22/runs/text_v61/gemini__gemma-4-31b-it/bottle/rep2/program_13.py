from lib61 import *
import numpy as np
import math

def get_neck_dir(part):
    """
    Identifies the direction from the foot to the neck of the bottle.
    The bottle is usually seen as a 'block'. Its long axis is part.box.u.
    """
    if not hasattr(part, 'box') or part.box is None:
        return np.array([1.0, 0.0])
    
    u = part.box.u
    pts = np.array(part.P)[:, :2]
    center_xy = part.box.center
    
    # Project points onto the long axis to divide the bottle into two halves
    proj = np.dot(pts - center_xy, u)
    half1 = pts[proj > 0]
    half2 = pts[proj < 0]
    
    def get_width(p):
        if len(p) < 5:
            return 100.0
        # Vector perpendicular to the long axis u
        v = np.array([-u[1], u[0]])
        # Width is the span along the perpendicular axis
        proj_v = np.dot(p - np.mean(p, axis=0), v)
        return np.max(proj_v) - np.min(proj_v)
    
    w1 = get_width(half1)
    w2 = get_width(half2)
    
    # The narrower end is the neck.
    return u if w1 < w2 else -u

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look') as s:
        sc = see(r)
        # Coaster is a round disc fixed to the table.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback to lid if disc detection fails
            coaster = sc.find('lid')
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
        coaster = sc.find('disc') or sc.find('lid')
        if coaster is None:
            return s.fail('perception')
            
        blocks = sc.all(kind='block')
        # The bottle is the longest block.
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)

        # To stand the bottle up using wrist pitch (reorient), the bottle's long axis
        # must be aligned with the arm's radial axis.
        az_coaster = math.atan2(coaster.center[1], coaster.center[0])
        
        # We create a dummy destination to get a grasp that is aligned with the arm's radius.
        # Using a height of 0.15m helps ensure reachability for the grasp.
        dest_align = place_at(coaster.center, z=0.15, orient=('axis', az_coaster))
        
        held_bottle, why = pick_for(r, bottle, dest_align)
        if held_bottle is None:
            return s.fail(why)
        
        # Lift the bottle slightly higher to give the wrist more room to pitch.
        r.lift(0.05)
        
        # Identify the neck direction (from foot to neck).
        u_neck = get_neck_dir(bottle)
        u_arm = np.array([math.cos(az_coaster), math.sin(az_coaster)])
        dot = np.dot(u_neck, u_arm)
        
        # Pitch angle:
        # If neck points away from base (dot > 0), a positive pitch tilts the 
        # far end (neck) upwards. If it points towards the base, we need negative pitch.
        angle = math.pi / 2 if dot > 0 else -math.pi / 2
        
        # Reorient the bottle to be vertical.
        # Pivot about the grip (TCP). We move the TCP slightly towards the base
        # during the rotation to avoid joint limits/workspace edges.
        to_point = r.tcp() - 0.03 * u_arm
        why_reorient = reorient(r, held_bottle, angle=angle, pivot='grip', to=to_point)
        if why_reorient:
            return s.fail(why_reorient)
        
        # The bottle is now vertical. 
        # The reference point (underside) of a vertical bottle is its foot.
        # We place this reference point on top of the coaster.
        final_place = place_at(coaster.center, z=coaster.top)
        
        # Move to the coaster center at the final height before lowering.
        # Using a linear move ensures we don't tilt the bottle.
        r.move_line(np.r_[coaster.center, final_place.z + 0.05], r.tcp()[1:], T=2.0)
        
        # Lower and release.
        why_lower = lower(r, held_bottle, final_place)
        if why_lower:
            return s.fail(why_lower)
            
        let_go(r, held_bottle)

    return None
