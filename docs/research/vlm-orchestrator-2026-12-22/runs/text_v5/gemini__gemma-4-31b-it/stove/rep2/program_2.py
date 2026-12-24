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
        
        # Identifying the stove, knob, and mark among blocks
        # Stove is a slab (largest block), Mark is a dot (smallest), Knob is in between
        blocks = sc.all('block')
        if len(blocks) < 2:
            # If the stove is identified as a 'tray', blocks will just be knob and mark
            stove = sc.find('tray')
            if len(blocks) < 2:
                return s.fail('perception')
            sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width)
            mark = sorted_blocks[0]
            knob = sorted_blocks[1]
        else:
            sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width)
            mark = sorted_blocks[0]
            knob = sorted_blocks[1]
            stove = sorted_blocks[-1]
            
        if pot is None or burner is None or knob is None or mark is None:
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
        # The pointer nose is a small protrusion sticking out of the knob base
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        
        # The pointer nose is the smallest protrusion (the grip bar is larger)
        nose = min(prots, key=lambda p: p.width)
        
        # Current pointer angle: from knob center to nose center
        theta_curr = np.arctan2(nose.center[1] - knob.center[1], 
                                 nose.center[0] - knob.center[0])
        
        # Target pointer angle: from knob center to mark center
        theta_target = np.arctan2(mark.center[1] - knob.center[1], 
                                   mark.center[0] - knob.center[0])
        
        # Shortest turn angle (wrapped to [-pi, pi])
        delta_theta = (theta_target - theta_curr + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob. We use place_at to center the grasp over the knob axis.
        # The gripper will grasp the grip bar/base.
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
            
        # Get current TCP position to define the rotation arc
        T_curr = r.tcp()
        
        # Vector from knob center to current TCP (keeping Z constant)
        knob_axis_xyz = np.r_[knob.center[0], knob.center[1], T_curr[2]]
        rel_pos = T_curr - knob_axis_xyz
        
        # Rotate the relative position vector by delta_theta around Z axis
        R_mat = rot(np.r_[0, 0, 1], delta_theta)
        rotated_rel = R_mat @ rel_pos
        
        # Target TCP position
        T_target = knob_axis_xyz + rotated_rel
        
        # Target orientation: the wrist rotates with the knob
        R_target = topdown_R(held_knob.plan.az + delta_theta)
        
        # Rotate the knob. For small radii, move_line is usually acceptable, 
        # but we use a reasonably slow speed to ensure the grip holds.
        r.move_line(T_target, R_target, T=2.0)
        
        # Release the knob and return to home
        r.open(0.08)
        r.home()

    return None
