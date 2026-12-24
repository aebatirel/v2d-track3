from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the knob to the red mark.
    The burner, knob, and mark are all on the stove top.
    Due to their low height, they might be merged into the stove top (tray/block) 
    by the 'see' function. We must attempt robust identification.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The pot is clearly an open cylinder.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Identify other parts. We search for burner (disc), and others (blocks).
        burner = sc.find('disc')
        blocks = sc.all('block')
        
        # In some cases, the stove top might be classified as a 'tray'.
        # We need the knob and the mark. They should be separate 'block' parts.
        # The stove top is the largest 'block' or the 'tray'.
        
        # Filter out the pot if it were misclassified as a block (unlikely)
        blocks = [b for b in blocks if b != pot]
        
        # Sort blocks by size (area) to distinguish Stove, Knob, and Mark
        blocks.sort(key=lambda b: b.length * b.width)
        
        # Identification logic based on size:
        # Mark: smallest block
        # Knob: second smallest block
        # Stove: largest block (if any)
        
        mark = None
        knob = None
        stove = None
        
        if len(blocks) >= 2:
            mark = blocks[0]
            knob = blocks[1]
            if len(blocks) >= 3:
                stove = blocks[-1]
        
        # If the stove was seen as a 'tray', the knob/mark should still be blocks.
        if stove is None:
            stove = sc.find('tray')
            
        # Fallback: if burner wasn't found as a 'disc', it might be a 'block'
        # The burner is typically larger than the knob but smaller than the stove.
        if burner is None and len(blocks) >= 3:
            # We assume: Mark < Knob < Burner < Stove
            # Re-evaluate blocks
            mark = blocks[0]
            knob = blocks[1]
            burner = blocks[2]
            stove = blocks[-1]

        if burner is None or knob is None or mark is None:
            # If perception fails, log what was actually seen to debug.
            s.note(parts_seen=[p.kind for p in sc.all()])
            return s.fail('perception')

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # The pot should be centered on the burner disc.
        # place_on handles the geometry of putting one part on another.
        dest_pot = place_on(burner, pot)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # The knob's pointer is a small protrusion.
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        
        # The nose is the narrowest protrusion (grip bar is wider).
        nose = min(prots, key=lambda p: p.width)
        
        # Current pointer angle: from knob center to nose center.
        # Pointer direction is the vector from knob center to nose center.
        theta_curr = np.arctan2(nose.center[1] - knob.center[1], 
                                 nose.center[0] - knob.center[0])
        
        # Target pointer angle: from knob center to mark center.
        theta_target = np.arctan2(mark.center[1] - knob.center[1], 
                                   mark.center[0] - knob.center[0])
        
        # Shortest turn angle (wrapped to [-pi, pi]).
        delta_theta = (theta_target - theta_curr + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob. We use place_at to define a top-down grasp.
        # We want to grasp the knob firmly, likely around the grip bar.
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
            
        # To turn the knob, we move the TCP in an arc around the knob axis.
        T_curr = r.tcp()
        knob_axis_xyz = np.r_[knob.center[0], knob.center[1], T_curr[2]]
        rel_pos = T_curr - knob_axis_xyz
        
        # We interpolate the turn to avoid sudden jumps and ensure stability.
        num_steps = 5
        for i in range(1, num_steps + 1):
            step_theta = delta_theta * (i / num_steps)
            R_mat = rot(np.r_[0, 0, 1], step_theta)
            rotated_rel = R_mat @ rel_pos
            T_step = knob_axis_xyz + rotated_rel
            # Wrist orientation follows the turn.
            R_step = topdown_R(held_knob.plan.az + step_theta)
            r.move_line(T_step, R_step, T=0.5)
        
        # Release and return home.
        r.open(0.08)
        r.home()

    return None

