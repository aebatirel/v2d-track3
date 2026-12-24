from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception: Identify pot (cup), burner (disc), stove (tray/block), knob (block), and mark (block).
    2. Place the pot on the burner using place_on and pick_for.
    3. Find the knob's pointer (nose) using protrusions.
    4. Calculate the rotation angle needed to align the nose with the mark.
    5. Grasp the knob and rotate the arm in an arc to turn the knob to the target angle.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify the pot (cup)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Identify the burner (disc)
        burner = sc.find('disc')
        if burner is None:
            return s.fail('perception')

        # 3. Identify the stove (largest flat object)
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                # Sort blocks by area to find the stove
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                stove = blocks[0]
            else:
                return s.fail('perception')
        
        # 4. Identify the knob and the mark
        # Both are blocks. The knob is larger and has protrusions. The mark is smaller.
        remaining_blocks = [b for b in sc.all('block') if b != stove]
        knob = None
        mark = None
        
        for b in remaining_blocks:
            if protrusions(b):
                knob = b
                break
        
        if knob is None:
            return s.fail('perception')
            
        # The mark is the other block (likely the smallest)
        for b in remaining_blocks:
            if b != knob:
                mark = b
                break
        
        if mark is None:
            return s.fail('perception')

        # Find the pointer nose on the knob
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        nose = prots[0]

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
        # place_on is ideal for putting a pot onto a burner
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
        
        # Grasp the knob. We use place_at the knob's center to get a valid grasp.
        # Since the knob is round, the library will choose a suitable azimuth.
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)

        # Execute the rotation of the knob
        # The TCP is now at the knob. We rotate the TCP in an arc around the knob axis.
        p_start = r.tcp()
        # Axis of rotation is the vertical through the knob center
        axis_xy = np.r_[knob.center[0], knob.center[1]]
        rel_vec_xy = p_start[:2] - axis_xy
        
        # We divide the rotation into small steps for smoothness and to avoid kinematic singularities
        steps = 20
        initial_az = held_knob.plan.az
        
        for i in range(1, steps + 1):
            theta = delta_theta * (i / steps)
            
            # Rotate the relative position vector
            rot_mat = rot(np.r_[0, 0, 1], theta)
            new_rel_xy = rot_mat @ rel_vec_xy
            
            # New target TCP position (keep z the same as the grasp)
            target_p = np.r_[axis_xy[0] + new_rel_xy[0], axis_xy[1] + new_rel_xy[1], p_start[2]]
            
            # Update wrist orientation to stay tangential to the knob as it turns
            target_R = topdown_R(initial_az + theta)
            
            # Move the arm. T=0.2s per step to ensure it's not too fast or slow.
            r.move_line(target_p, target_R, T=0.2)
            
        # Release the knob and return to home position
        r.open(0.08)
        r.home()

    return None
