from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: 
       - Identify the Bottle as the longest block.
       - Identify the Coaster as a disc or a round block.
       - Identify the Cube as a block on the coaster or as a 'lid' object.
    2. Clear the Cube:
       - Use pick_for with at='mid' to reliably grasp the cube.
       - Place it aside.
    3. Stand the Bottle:
       - Define the target destination as the coaster center at the coaster's top height.
       - Pick the bottle.
       - Align the bottle's axis radially to the arm's base to simplify reorientation.
       - Determine the foot's position (the wider end of the bottle).
       - Use reorient to pivot the bottle about its foot, standing it upright on the coaster.
       - Put the bottle down.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify Bottle: the longest block.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
        
        # Identify Coaster and Cube.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback: look for a round block as the coaster.
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        
        # Find the cube: block on coaster or lid knob.
        cube = None
        lid = sc.find('lid')
        if lid:
            cube = lid # The lid is perceived as the cube+coaster assembly; pick_for picks the knob.
        elif coaster:
            # Look for a block on the coaster.
            for b in blocks:
                if b != bottle and b.on == coaster:
                    cube = b
                    break
            if cube is None:
                # Fallback: smallest block that isn't the bottle.
                others = [b for b in blocks if b != bottle]
                if others:
                    cube = min(others, key=lambda b: b.length)
        
        if coaster is None or bottle is None or cube is None:
            s.note(found_coaster=coaster is not None, 
                   found_bottle=bottle is not None, 
                   found_cube=cube is not None)
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Use at='mid' to avoid missing the knob if it's small.
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh perception for bottle and coaster.
        sc = see(r)
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)
        
        coaster = sc.find('disc')
        if coaster is None:
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        if coaster is None:
            return s.fail('perception')

        # Identify the Foot (wider end) of the bottle.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 0.0
            # Width as the average perpendicular distance to the axis.
            dists = [abs((p[0]-c_xy[0])*u[1] - (p[1]-c_xy[1])*u[0]) for p in pts]
            return np.mean(dists)
            
        # foot_dir is the unit vector from bottle center to the foot.
        foot_dir = u if get_width(p_plus) > get_width(p_minus) else -u
        
        # Goal: bottle reference point (foot) at coaster center, coaster top height.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        # To reorient reliably, align the bottle's axis with the arm's radial axis.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        
        # Lift slightly and align to radial azimuth.
        r.move_line(pos + np.array([0, 0, 0.05]), topdown_R(az_arm), T=1.5)
        
        # Determine if the foot is now distal (away from base) or proximal.
        # We project the original foot_dir onto the radial vector to see where it points.
        # Note: pick_for manages the rotation of the part.
        is_foot_distal = np.dot(foot_dir, arm_vec) > 0
        
        # Calculate world position of the foot before reorienting.
        # Reference point is bottle center.
        pos_now = held_bottle.where(r)
        foot_pos = pos_now + (arm_vec if is_foot_distal else -arm_vec) * (bottle.length / 2.0)
        
        # Pitch angle: +pi/2 pivots distal end down, -pi/2 pivots proximal end down.
        angle = math.pi / 2 if is_foot_distal else -math.pi / 2
        
        # Pivot about the foot, moving it to the coaster center.
        why = reorient(r, held_bottle, angle, pivot=foot_pos, 
                       to=np.r_[coaster.center, coaster.top], keep_above=0.01)
        if why:
            return s.fail(why)
            
        # Finally, put it down.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

