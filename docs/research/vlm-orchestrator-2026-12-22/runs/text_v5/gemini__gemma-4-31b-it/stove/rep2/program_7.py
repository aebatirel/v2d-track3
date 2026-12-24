from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception: Identify pot (cup), burner (disc), stove (tray/block), knob (block), and mark (block).
    2. Place the pot on the burner using place_on.
    3. Identify the knob's pointer (nose) using protrusions.
    4. Calculate the rotation angle needed to align the nose with the mark.
    5. Grasp the knob and rotate it in an arc to align the pointer with the mark.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        r.log("seen_parts", parts=[p.kind for p in sc.parts])
        
        # 1. Identify the pot (cup)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Identify the stove
        # The stove is the largest object that is either a tray or a block.
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                stove = blocks[0]
            else:
                return s.fail('perception')
        
        # 3. Identify the burner (disc)
        burner = sc.find('disc')
        if burner is None:
            # Fallback: search for a block that looks like a disc (small, round)
            blocks = [b for b in sc.all('block') if b != stove]
            for b in blocks:
                if b.box and b.box.shape == 'round' and 0.05 < b.length < 0.08:
                    burner = b
                    break
            if burner is None:
                return s.fail('perception')

        # 4. Identify the knob and the mark
        # Both are blocks. The knob is larger and typically has protrusions (the grip and nose).
        remaining_blocks = [b for b in sc.all('block') if b != stove and b != burner]
        
        # Need at least 2 blocks for knob and mark
        if len(remaining_blocks) < 2:
            # Try to see if the burner was mistakenly identified as a block
            # and look for others
            return s.fail('perception')
            
        # The knob is usually larger than the mark (which is a 6mm dot)
        remaining_blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        knob = remaining_blocks[0]
        mark = remaining_blocks[1]
        
        # Find the pointer nose on the knob
        prots = protrusions(knob)
        if not prots:
            # The nose might be the smallest protrusion
            return s.fail('perception')
        # The nose is usually the most prominent protrusion or a specific one. 
        # We'll take the one furthest from the knob's center.
        nose = max(prots, key=lambda p: np.linalg.norm(np.r_[p.center[0]-knob.center[0], p.center[1]-knob.center[1]]))

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
        # Put the pot on the burner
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
        
        curr_phi = np.arctan2(curr_dir[1], curr_dir[0])
        target_phi = np.arctan2(target_dir[1], target_dir[0])
        
        # Shortest angular distance to turn the knob
        delta_theta = (target_phi - curr_phi + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)

        # Execute the rotation of the knob in an arc
        p_start = r.tcp()
        axis_xy = np.r_[knob.center[0], knob.center[1]]
        rel_vec_xy = p_start[:2] - axis_xy
        
        # Rotate the TCP in small steps to maintain control and avoid singularities
        steps = 15
        initial_az = held_knob.plan.az
        
        for i in range(1, steps + 1):
            theta = delta_theta * (i / steps)
            
            # Rotation matrix for z-axis
            cos_t, sin_t = np.cos(theta), np.sin(theta)
            rot_mat = np.array([[cos_t, -sin_t], [sin_t, cos_t]])
            new_rel_xy = rot_mat @ rel_vec_xy
            
            # Target TCP position and orientation
            target_p = np.r_[axis_xy[0] + new_rel_xy[0], axis_xy[1] + new_rel_xy[1], p_start[2]]
            target_R = topdown_R(initial_az + theta)
            
            r.move_line(target_p, target_R, T=0.2)
            
        # Release the knob
        r.open(0.06)
        r.home()

    return None

