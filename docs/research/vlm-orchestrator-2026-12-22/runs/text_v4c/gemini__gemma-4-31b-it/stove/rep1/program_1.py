from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the knob to the red mark.
    - Pot is a 'cup'
    - Burner is the largest 'disc'
    - Mark is the smallest 'disc'
    - Knob is a 'block' (or another 'disc')
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        discs = sc.all('disc')
        
        if len(discs) < 2:
            return s.fail('perception')
            
        # Burner is the largest disc, Mark is the smallest disc
        discs.sort(key=lambda d: d.radius, reverse=True)
        burner = discs[0]
        mark = discs[-1]
        
        # Knob is likely a 'block' or the remaining disc
        knob = sc.find('block')
        if knob is None:
            for d in discs:
                if d != burner and d != mark:
                    knob = d
                    break
        
        if pot is None or burner is None or mark is None or knob is None:
            return s.fail('perception')
        
        s.note(pot=pot.center, burner=burner.center, mark=mark.center, knob=knob.center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Use place_on for placing the pot on top of the burner disc
        dest_pot = place_on(burner, pot)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn knob to mark
    with step(r, 'turn_knob') as s:
        # Grasp the knob
        # We use a simple place_at as a reference for picking the knob
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
        
        # Target angle is the direction from knob centre to the red mark
        knob_xy = np.array(knob.center)
        mark_xy = np.array(mark.center)
        target_vec = mark_xy - knob_xy
        theta_target = math.atan2(target_vec[1], target_vec[0])
        
        # To turn the knob, we move the TCP in an arc.
        # The pointer nose is at one end of the grip bar. 
        # The pick_for helper for a 'block' grasps across the long axis (grip bar).
        # The jaws are along the gripper's x-axis (azimuth).
        # By setting the azimuth to theta_target, the grip bar aligns with the mark.
        # We move the TCP to a position offset from the knob center to apply torque.
        
        R_arc = 0.04  # 4 cm offset to ensure we are turning it
        z_knob = knob.top
        
        # We want the pointer (one end of the grip bar) to align with theta_target.
        # We move the TCP to (theta_target + pi) so that the gripper is on the 
        # opposite side of the knob from the mark, pushing/pulling the bar into place.
        target_tcp_xy = (
            knob_xy[0] + R_arc * math.cos(theta_target + math.pi),
            knob_xy[1] + R_arc * math.sin(theta_target + math.pi)
        )
        
        # Use move_line to rotate the knob smoothly. 
        # The azimuth theta_target ensures the jaws are aligned with the target vector.
        r.move_line(
            (*target_tcp_xy, z_knob), 
            topdown_R(theta_target), 
            T=3.0
        )
        
        # Release the knob
        let_go(r, held_knob)

    return None

