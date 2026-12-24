from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception:
       - Identify the pot (cup).
       - Identify the stove (tray or largest block).
       - Identify the burner (disc or round block on the stove).
       - Identify the knob (block with protrusions on the stove).
       - Identify the mark (smallest block on the stove).
    2. Move Pot:
       - Place the pot on the burner using place_on.
    3. Turn Knob:
       - Determine current pointer direction from the knob's nose protrusion.
       - Determine target direction from the mark's position relative to the knob.
       - Calculate the rotation angle (shortest path).
       - Pick the knob, rotate the TCP in an arc, and release.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Stove
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                # Stove is the largest flat object on the table
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                stove = blocks[0]
            else:
                return s.fail('perception')
        
        # 3. Burner
        # The burner is a black disc on the stove top.
        burner = sc.find('disc', exclude=[pot, stove])
        if burner is None:
            # Fallback: search for a round block that is on or near the stove
            round_blocks = [p for p in sc.all('block') if p != stove and p.box and p.box.shape == 'round']
            if round_blocks:
                # The burner is likely the one closest to the stove center
                round_blocks.sort(key=lambda b: np.linalg.norm(b.center - stove.center))
                burner = round_blocks[0]
        
        if burner is None:
            return s.fail('perception')
        
        # 4. Knob and Mark
        # Filter objects that are on the stove and not the burner or pot
        on_stove = [p for p in sc.parts if p != pot and p != stove and p != burner]
        
        knob = None
        for p in on_stove:
            if p.kind == 'block' and protrusions(p):
                knob = p
                break
        
        if knob is None:
            return s.fail('perception')
            
        # The mark is the smallest block on the stove top
        mark_candidates = [p for p in on_stove if p.kind == 'block' and p != knob]
        if not mark_candidates:
            return s.fail('perception')
        
        mark_candidates.sort(key=lambda p: p.length * p.width)
        mark = mark_candidates[0]

        # Identify the pointer nose for current direction
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        # The nose is the protrusion furthest from the knob's center
        nose = max(prots, key=lambda p: np.linalg.norm(p.center - knob.center))

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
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
        
        # Grasp the knob. Using a generic place_at for the pick_for reachability check.
        # z=0.0 allows the library to find the top of the block.
        dest_knob = place_at(knob.center, z=0.0)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)

        # Rotate the knob in an arc using move_line.
        # Start state
        p_start = r.tcp()
        center_xy = np.r_[knob.center[0], knob.center[1]]
        rel_vec_xy = p_start[:2] - center_xy
        initial_az = held_knob.plan.az
        
        # Interpolate the rotation in small steps for a smooth arc
        num_steps = 15
        for i in range(1, num_steps + 1):
            theta = delta_phi * (i / num_steps)
            
            # Rotate the relative TCP position
            cos_t, sin_t = math.cos(theta), math.sin(theta)
            rot_mat_2d = np.array([[cos_t, -sin_t], [sin_t, cos_t]])
            new_rel_xy = rot_mat_2d @ rel_vec_xy
            
            # Target TCP position and orientation
            target_p = np.r_[center_xy[0] + new_rel_xy[0], center_xy[1] + new_rel_xy[1], p_start[2]]
            target_R = topdown_R(initial_az + theta)
            
            r.move_line(target_p, target_R, T=0.2)
            
        # Release the knob and return to home
        r.open(0.06)
        r.home()

    return None
