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
        
        # Stove: large flat slab. Likely 'tray' (low, long, wide). 
        # Fallback to 'block' if 'tray' is not detected.
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block', exclude=()) # Largest block is likely stove
            # Filter by size if multiple blocks are found
            all_blocks = sc.all('block')
            if all_blocks:
                stove = max(all_blocks, key=lambda p: p.length * p.width)
        
        if stove is None:
            return s.fail('perception: stove not found')
            
        # Pot: open cylinder. Likely 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception: pot not found')
            
        # Burner: black disc on the stove.
        burner = sc.find('disc', near=stove)
        if burner is None:
            # Fallback: Find a disc or block on the stove top.
            on_stove = [p for p in sc.all() if p != stove and p.on == stove]
            # Burner is the largest disc/block on the stove top (ignoring pot)
            if on_stove:
                burner = max(on_stove, key=lambda p: p.radius if p.kind == 'disc' else p.length)
            else:
                return s.fail('perception: burner not found')

        # Knob and Mark: other objects on the stove.
        # Knob is a round base with a grip bar. Mark is a small red dot.
        # Both are likely 'block' (or 'disc' for mark).
        others = [p for p in sc.all() if p != stove and p != pot and p != burner]
        if len(others) >= 2:
            # Sort by size: the knob is significantly larger than the mark.
            others_sorted = sorted(others, key=lambda p: p.length * p.width, reverse=True)
            knob = others_sorted[0]
            mark = others_sorted[1]
        elif len(others) == 1:
            return s.fail('perception: missing knob or mark')
        else:
            return s.fail('perception: missing knob and mark')

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner is a disc on the stove; place_on handles centering.
        dest_pot = place_on(burner, pot)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob
    with step(r, 'turn_knob') as s:
        # The pointer is the white nose sticking out.
        # It should be detected as a protrusion of the knob.
        prots = protrusions(knob)
        if prots:
            # The nose is the protrusion furthest from the knob's center.
            nose = max(prots, key=lambda p: np.linalg.norm(p.center - knob.center))
            curr_angle = np.arctan2(nose.center[1] - knob.center[1], 
                                    nose.center[0] - knob.center[0])
        else:
            # Fallback: Use knob's azimuth if protrusion detection fails.
            curr_angle = knob.az

        # Target angle: from knob center to mark center.
        target_angle = np.arctan2(mark.center[1] - knob.center[1], 
                                  mark.center[0] - knob.center[0])
        
        # Compute shortest rotation distance.
        diff = (target_angle - curr_angle + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob. 
        # Use a dummy place_at to ensure pick_for plans a valid grasp.
        knob_place = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, knob_place)
        if held_knob is None:
            return s.fail(why)
            
        # Rotate the knob by moving the TCP in an arc.
        # We keep the gripper's wrist orientation fixed relative to the base.
        p_start = r.tcp()
        v_start = p_start[:2] - knob.center
        dist_r = np.linalg.norm(v_start)
        theta_start = np.arctan2(v_start[1], v_start[0])
        theta_end = theta_start + diff
        
        # Approximate the arc with small linear segments.
        n_steps = 10
        for i in range(1, n_steps + 1):
            u = i / n_steps
            angle_now = theta_start + u * diff
            p_now_xy = knob.center + dist_r * np.array([np.cos(angle_now), np.sin(angle_now)])
            # Move to the next point in the arc.
            r.move_line(np.r_[p_now_xy, p_start[2]], p_start[3:], T=0.2)
        
        # Release the knob.
        let_go(r, held_knob)

    return None
