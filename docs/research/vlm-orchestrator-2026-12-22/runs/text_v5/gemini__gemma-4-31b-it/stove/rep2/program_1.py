from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the knob to the red mark.
    """
    # 1. Perception: Find all key parts in the scene
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The pot is an open cylinder (cup)
        pot = sc.find('cup')
        # The burner is a black disc
        burner = sc.find('disc')
        
        # The stove is the largest block
        stove = sc.find('block')
        if stove is None:
            return s.fail('perception')
            
        # The other blocks are the knob and the mark
        all_blocks = sc.all('block')
        other_blocks = [b for b in all_blocks if b.id != stove.id]
        
        if len(other_blocks) < 2:
            return s.fail('perception')
            
        # The mark is the smallest block (red dot), the knob is the larger of the two
        mark = min(other_blocks, key=lambda b: b.length * b.width)
        knob = max(other_blocks, key=lambda b: b.length * b.width)
        
        if pot is None or burner is None:
            return s.fail('perception')

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Use place_on to center the pot on the burner disc
        dest_pot = place_on(burner, pot)
        
        # Pick the pot for this destination
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        # Put the pot on the burner
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Identify current pointer direction using protrusions
        # The pointer nose is a protrusion sticking out of the side of the knob base
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        
        nose = prots[0] # The nose is the primary protrusion
        
        # Current pointer angle: from knob center to nose center
        theta_curr = np.arctan2(nose.center[1] - knob.center[1], 
                                 nose.center[0] - knob.center[0])
        
        # Target pointer angle: from knob center to mark center
        theta_target = np.arctan2(mark.center[1] - knob.center[1], 
                                   mark.center[0] - knob.center[0])
        
        # Shortest turn angle
        delta_theta = (theta_target - theta_curr + np.pi) % (2 * np.pi) - np.pi
        
        # Use pick_for to get a stable grasp on the knob's grip bar
        # We define a place_at the knob's center to let the library plan a top-down grasp
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
            
        # The robot has now grabbed the knob and lifted slightly.
        # We calculate the movement to rotate the knob by delta_theta.
        T_curr = r.tcp()
        
        # Vector from knob center to current TCP
        rel_pos = T_curr - np.r_[knob.center, T_curr[2]]
        
        # Rotate the relative position vector
        # rot(axis, angle) returns a rotation matrix
        rotated_rel = rot(np.r_[0, 0, 1], delta_theta) @ rel_pos
        
        # Target TCP position
        T_target = np.r_[knob.center, T_curr[2]] + rotated_rel
        
        # Target rotation: the jaws must rotate with the knob
        R_target = topdown_R(held_knob.plan.az + delta_theta)
        
        # Move the arm in a smooth line to the target position
        # Since the knob is fixed, this rotates the knob about its axis
        r.move_line(T_target, R_target, T=2.5)
        
        # Release and reset
        r.open()
        r.home()

    return None

