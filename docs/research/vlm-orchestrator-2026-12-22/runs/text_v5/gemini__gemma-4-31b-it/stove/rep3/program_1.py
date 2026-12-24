from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove, and turn the stove's knob 
    until its pointer points at the red mark beside it.
    """
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # The stove is the largest block
        stove = sc.find('block')
        if stove is None:
            return s.fail('perception: stove not found')
            
        # Find all other blocks to distinguish knob and mark
        all_blocks = sc.all('block')
        others = [b for b in all_blocks if b != stove]
        
        # Knob is the round block
        knob = next((b for b in others if b.box and b.box.shape == 'round'), None)
        if knob is None:
            return s.fail('perception: knob not found')
            
        # Mark is typically the smallest remaining block
        mark_candidates = [b for b in others if b != knob]
        if not mark_candidates:
            return s.fail('perception: mark not found')
        mark = min(mark_candidates, key=lambda b: b.length * b.width)
        
        # Burner is a disc or a block on the stove
        burner = sc.find('disc', near=stove)
        if burner is None:
            # If not a disc, it's the other block that isn't the knob or mark
            burner = next((b for b in others if b != knob and b != mark), None)
            
        if pot is None or burner is None or mark is None:
            return s.fail('perception: missing parts')

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner is a black disc on the stove; place_on handles centering
        dest_pot = place_on(burner, pot)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob
    with step(r, 'turn_knob') as s:
        # Find current pointer angle using protrusions
        # The white pointer nose is a protrusion sticking out from the rim
        prots = protrusions(knob)
        if not prots:
            # Fallback: assume pointer is along the long axis of the grip bar (if seen as a block)
            curr_angle = knob.az
        else:
            # The nose is the protrusion furthest from the center
            nose = max(prots, key=lambda p: np.linalg.norm(p.center - knob.center))
            curr_angle = np.arctan2(nose.center[1] - knob.center[1], 
                                    nose.center[0] - knob.center[0])
        
        # Target angle is the direction from knob center to mark center
        target_angle = np.arctan2(mark.center[1] - knob.center[1], 
                                  mark.center[0] - knob.center[0])
        
        # Shorter way round
        diff = (target_angle - curr_angle + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob. Since it's fixed, we use pick_for to get the grasp,
        # but we won't use 'put' to set it down.
        # A simple place_at allows pick_for to plan a reachable top-down grasp.
        knob_place = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, knob_place)
        if held_knob is None:
            return s.fail(why)
            
        # To turn the knob, we move the TCP in an arc around the knob center
        p_start = r.tcp()
        v_start = p_start[:2] - knob.center
        dist = np.linalg.norm(v_start)
        angle_start = np.arctan2(v_start[1], v_start[0])
        angle_end = angle_start + diff
        
        # Use a few linear segments to approximate the arc
        n_steps = 6
        for i in range(1, n_steps + 1):
            u = i / n_steps
            angle_now = angle_start + u * diff
            p_now_xy = knob.center + dist * np.array([np.cos(angle_now), np.sin(angle_now)])
            
            # Keep rotation constant relative to the base or rotate slightly
            # For a simple turn, maintaining the grasp orientation often works
            r.move_line(np.r_[p_now_xy, p_start[2]], p_start[3:], T=0.4)
            
        # Release the knob
        let_go(r, held_knob)

    return None

