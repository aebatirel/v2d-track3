from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception:
       - Identify the pot (cup).
       - Identify the stove (largest non-pot part, likely a tray or block).
       - Identify the burner, knob, and mark from the remaining parts on the stove.
       - If parts are not seen separately, we rely on a flexible identification process.
    2. Move Pot:
       - Place the pot on the burner using place_on.
    3. Turn Knob:
       - Find the knob's pointer (the nose protrusion).
       - Determine the target direction from the mark's position.
       - Calculate the rotation angle.
       - Pick the knob, rotate the TCP in an arc, and release.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Stove
        # Stove is the largest non-pot part.
        all_parts = sc.all()
        if pot in all_parts:
            all_parts.remove(pot)
        
        if not all_parts:
            return s.fail('perception')
            
        # Sort by approximate surface area to find the stove top
        all_parts.sort(key=lambda p: (p.length * p.width) if (p.length and p.width) else 0, reverse=True)
        stove = all_parts[0]
        
        # 3. Burner, Knob, and Mark
        # The others should be the remaining parts, likely on the stove.
        others = all_parts[1:]
        
        # Burner: Disc or round block
        burner = None
        for p in others:
            if p.kind == 'disc' or (p.box and p.box.shape == 'round'):
                burner = p
                break
        
        if burner is None:
            # Fallback: search for a small round block
            round_blocks = [p for p in others if p.box and p.box.shape == 'round']
            if round_blocks:
                burner = round_blocks[0]
            else:
                return s.fail('perception')
        
        # Knob: Block with a size around 3cm.
        knob = None
        for p in others:
            if p != burner and p.kind == 'block' and (0.02 < p.width < 0.06):
                knob = p
                break
        
        if knob is None:
            return s.fail('perception')
            
        # Mark: The smallest block on the stove top.
        mark_candidates = [p for p in others if p != burner and p != knob and p.kind == 'block']
        if not mark_candidates:
            # If we didn't find a 'block' mark, maybe it's a very small disc
            mark_candidates = [p for p in others if p != burner and p != knob]
            
        if not mark_candidates:
            return s.fail('perception')
            
        mark_candidates.sort(key=lambda p: (p.length * p.width) if (p.length and p.width) else 0)
        mark = mark_candidates[0]

        # Knob's Pointer (Nose)
        # The knob is a block. The nose is a protrusion on its side.
        prots = protrusions(knob)
        if not prots:
            # Try finding a feature on the knob if it's a block
            return s.fail('perception')
        # The pointer nose is the protrusion furthest from the knob's center
        nose = max(prots, key=lambda p: np.linalg.norm(np.r_[p.center] - np.r_[knob.center]))

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
        # Pot goes on top of the burner.
        dest_pot = place_on(burner, pot)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Phase 2: Turn Knob to Mark
    with step(r, 'turn_knob') as s:
        # Current pointer direction: vector from knob center to nose center
        curr_dir = np.r_[nose.center[0] - knob.center[0], nose.center[1] - knob.center[1]]
        # Target pointer direction: vector from knob center to mark center
        target_dir = np.r_[mark.center[0] - knob.center[0], mark.center[1] - knob.center[1]]
        
        curr_phi = math.atan2(curr_dir[1], curr_dir[0])
        target_phi = math.atan2(target_dir[1], target_dir[0])
        
        # Shortest angular distance to rotate (within -pi to pi)
        delta_phi = (target_phi - curr_phi + math.pi) % (2 * math.pi) - math.pi
        
        # Grasp the knob. 
        # Using place_at to ensure a reachable grasp for the rotation arc.
        dest_knob = place_at(knob.center, z=0.0)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)

        # Rotate the knob in an arc.
        p_start = r.tcp()
        center_xy = np.r_[knob.center[0], knob.center[1]]
        rel_vec_xy = p_start[:2] - center_xy
        initial_az = held_knob.plan.az
        
        # Interpolate the rotation in small steps
        num_steps = 20
        for i in range(1, num_steps + 1):
            theta = delta_phi * (i / num_steps)
            
            # Rotate the relative TCP position
            cos_t, sin_t = math.cos(theta), math.sin(theta)
            rot_mat_2d = np.array([[cos_t, -sin_t], [sin_t, cos_t]])
            new_rel_xy = rot_mat_2d @ rel_vec_xy
            
            # Target TCP position and orientation
            target_p = np.r_[center_xy[0] + new_rel_xy[0], center_xy[1] + new_rel_xy[1], p_start[2]]
            target_R = topdown_R(initial_az + theta)
            
            r.move_line(target_p, target_R, T=0.1)
            
        # Release and home
        r.open(0.06)
        r.home()

    return None

