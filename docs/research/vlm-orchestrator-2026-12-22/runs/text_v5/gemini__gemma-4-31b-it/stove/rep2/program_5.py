from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perceive the pot (cup), burner (disc), stove (tray/block), knob (block), and mark (block).
    2. Place the pot on the burner.
    3. Use the knob's protrusion (nose) to find the current pointer direction.
    4. Rotate the knob to align the pointer with the mark.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Identify the stove
        # The stove is the largest flat object, likely a tray or a large block.
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                stove = blocks[0]
            else:
                return s.fail('perception')
        
        # 3. Identify the burner
        # The burner is a black disc (6-7cm diameter), which fits the 'disc' definition.
        burner = sc.find('disc')
        if burner is None:
            # Fallback: search for a small block on the stove top
            burner = sc.find('block', near=stove, within=0.1, exclude=[stove])
        
        if burner is None:
            return s.fail('perception')

        # 4. Identify the knob
        # The knob is a block (round base + bar) distinct from the stove.
        knob = sc.find('block', exclude=[stove, burner])
        if knob is None:
            return s.fail('perception')

        # 5. Identify the mark
        # The mark is a small red dot, which should be identified as a block.
        mark = sc.find('block', exclude=[stove, burner, knob])
        if mark is None:
            return s.fail('perception')

        # 6. Find the pointer nose using protrusions
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        nose = prots[0]

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
        # place_on handles centering on the base and maintaining upright posture.
        dest_pot = place_on(burner, pot)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Phase 2: Turn Knob to Mark
    with step(r, 'turn_knob') as s:
        # Current pointer direction: from knob center through nose.
        curr_dir = np.r_[nose.center[0] - knob.center[0], nose.center[1] - knob.center[1]]
        # Target pointer direction: from knob center through mark center.
        target_dir = np.r_[mark.center[0] - knob.center[0], mark.center[1] - knob.center[1]]
        
        curr_phi = np.arctan2(curr_dir[1], curr_dir[0])
        target_phi = np.arctan2(target_dir[1], target_dir[0])
        
        # Find shortest angular distance
        delta_theta = (target_phi - curr_phi + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob. pick_for to a place_at creates a valid grasp.
        # We use the knob's center and height.
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)

        # Perform the rotation.
        # To turn the knob, we move the TCP in an arc around the knob's axis.
        tcp_now = r.tcp()
        knob_axis = np.r_[knob.center[0], knob.center[1], tcp_now[2]]
        rel_vec = tcp_now - knob_axis
        
        # Interpolate the rotation for stability
        steps = 10
        for i in range(1, steps + 1):
            angle = delta_theta * (i / steps)
            rot_mat = rot(np.r_[0, 0, 1], angle)
            new_rel = rot_mat @ rel_vec
            target_tcp = knob_axis + new_rel
            
            # Update the wrist orientation to follow the turn.
            # held_knob.plan.az is the initial grasp azimuth.
            new_R = topdown_R(held_knob.plan.az + angle)
            r.move_line(target_tcp, new_R, T=0.5)
            
        # Release and clear
        r.open(0.08)
        r.home()

    return None

ACTION: TEST
