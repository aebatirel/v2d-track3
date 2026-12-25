from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: 
       - Bottle: Longest block.
       - Coaster: Round disc or round block.
       - Cube: Block on coaster or the knob of a 'lid' (where lid is cube+coaster).
    2. Clear the Cube:
       - Identify cube. Use pick_for (handling 'lid' special case) and place_aside.
    3. Stand the Bottle:
       - Identify the foot (the wider end) of the bottle.
       - Plan a destination such that the bottle's foot will be at the coaster center.
       - Pick the bottle, align it radially to the arm, and reorient it about its foot
         to stand it upright (neck up) on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the Bottle: the longest block.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
        
        # Identify Coaster and Cube.
        lid = sc.find('lid')
        if lid:
            # If perceived as a lid, the cube is the knob and the coaster is the plate.
            coaster = lid
            cube = lid
        else:
            coaster = sc.find('disc')
            if coaster is None:
                # Fallback: look for a round block as the coaster.
                for b in blocks:
                    if b.box and b.box.shape == 'round':
                        coaster = b
                        break
            
            cube = None
            if coaster:
                # Find block sitting on the coaster (exclude bottle).
                for b in blocks:
                    if b != bottle and b.on == coaster:
                        cube = b
                        break
                if cube is None and blocks:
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
            
        # For a 'lid' object, pick_for defaults to grabbing the knob.
        # We omit at='mid' and ref_z to let the library use the lid's geometry.
        if cube.kind == 'lid':
            held_cube, why = pick_for(r, cube, dest_cube)
        else:
            held_cube, why = pick_for(r, cube, dest_cube, at='mid')
            
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Fresh look for current positions.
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

        # Identify Foot vs Neck using point width along the axis.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 0.0
            dists = [abs((p[0]-c_xy[0])*u[1] - (p[1]-c_xy[1])*u[0]) for p in pts]
            return np.mean(dists)
            
        foot_dir = u if get_width(p_plus) > get_width(p_minus) else -u
        foot_offset = foot_dir * (bottle.length / 2.0)
        
        # Target the reference point (center) such that the foot ends up on the coaster center.
        target_center = np.array(coaster.center) - foot_offset
        dest_bottle = place_at(target_center, z=coaster.top)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        # To use reorient reliably, align bottle axis radially to the arm.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        
        # Move to align with arm radial vector.
        # Note: pos is 3D (x, y, z).
        r.move_line(pos + np.array([0, 0, 0.05]), topdown_R(az_arm), T=1.5)
        
        # Now determine if the foot is distal (away from base) or proximal.
        # Since the axis is now radial, we check the dot product of original foot_dir
        # with the radial vector (approximately).
        # Because pick_for rotates the part, we use the projected foot_dir.
        is_foot_distal = np.dot(foot_dir, arm_vec) > 0
        
        # Current foot position in world coords.
        pos_now = held_bottle.where(r)
        foot_pos = pos_now + (arm_vec if is_foot_distal else -arm_vec) * (bottle.length / 2.0)
        
        # Pitch pi/2 turns the hand horizontal (pointing away from base).
        # If foot is distal, +pi/2 rotates the distal end (foot) down.
        # If foot is proximal, -pi/2 rotates the proximal end (foot) down.
        angle = math.pi / 2 if is_foot_distal else -math.pi / 2
        
        # Pivot around the foot and move the foot to the coaster's center.
        why = reorient(r, held_bottle, angle, pivot=foot_pos, 
                       to=np.r_[coaster.center, coaster.top], keep_above=0.02)
        if why:
            return s.fail(why)
            
        # Final put down.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

