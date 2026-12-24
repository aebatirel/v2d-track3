from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception:
       - Find the pot (cup).
       - Find the stove (tray or largest block).
       - Find the burner (disc or round block).
       - Find the knob (block with protrusions).
       - Find the mark (smallest remaining block).
    2. Move pot to burner:
       - Use place_on(burner, pot).
       - pick_for and put.
    3. Turn knob to mark:
       - Identify current pointer direction using protrusions.
       - Identify target direction (vector from knob center to mark).
       - Pick the knob.
       - Move in an arc using r.move_line to rotate the knob.
       - Release.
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
                # Stove is the largest flat object
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                stove = blocks[0]
            else:
                return s.fail('perception')
        
        # 3. Burner, Knob, and Mark
        # They are located on the stove. Filter out pot and stove.
        others = [p for p in sc.parts if p != pot and p != stove]
        
        # Burner: a black disc
        burner = sc.find('disc', exclude=[pot, stove])
        if burner is None:
            # Fallback: search for a round block
            round_blocks = [p for p in others if p.kind == 'block' and p.box and p.box.shape == 'round']
            if round_blocks:
                burner = round_blocks[0]
        
        if burner is None:
            return s.fail('perception')
        
        # Knob and Mark: remaining blocks
        remaining_blocks = [p for p in others if p.kind == 'block' and p != burner]
        knob = None
        mark = None
        
        # The knob is the block with protrusions (the grip bar and nose)
        for b in remaining_blocks:
            if protrusions(b):
                knob = b
                break
        
        if knob is None:
            return s.fail('perception')
            
        # The mark is the smallest remaining block
        mark_candidates = [b for b in remaining_blocks if b != knob]
        if mark_candidates:
            mark_candidates.sort(key=lambda b: b.length * b.width)
            mark = mark_candidates[0]
        
        if mark is None:
            return s.fail('perception')

        # Identify the pointer nose for direction
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        # The nose is typically the most prominent/distant protrusion from center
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
        
        # Shortest angular distance to rotate
        delta_theta = (target_phi - curr_phi + math.pi) % (2 * math.pi) - math.pi
        
        # Grasp the knob
        # We use a simple place_at to allow pick_for to plan a top-down grasp
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)

        # Move the knob in an arc
        # Initial TCP state
        p_start = r.tcp()
        center_xy = np.r_[knob.center[0], knob.center[1]]
        rel_vec_xy = p_start[:2] - center_xy
        initial_az = held_knob.plan.az
        
        # Small steps for the arc
        num_steps = 12
        for i in range(1, num_steps + 1):
            theta = delta_theta * (i / num_steps)
            
            # Rotate the relative TCP position
            cos_t, sin_t = math.cos(theta), math.sin(theta)
            rot_mat_2d = np.array([[cos_t, -sin_t], [sin_t, cos_t]])
            new_rel_xy = rot_mat_2d @ rel_vec_xy
            
            # Target TCP position (keeping z constant)
            target_p = np.r_[center_xy[0] + new_rel_xy[0], center_xy[1] + new_rel_xy[1], p_start[2]]
            # Target TCP orientation (updating azimuth to keep jaws square to the knob)
            target_R = topdown_R(initial_az + theta)
            
            r.move_line(target_p, target_R, T=0.2)
            
        # Release the knob and return to home
        r.open(0.06)
        r.home()

    return None

ACTION: TEST
