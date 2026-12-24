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
        
        # The stove is likely seen as a 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        # The pot is an open cylinder, typically seen as a 'cup'
        pot = sc.find('cup')
        
        if stove is None:
            return s.fail('perception: stove not found')
        if pot is None:
            return s.fail('perception: pot not found')
            
        # Burner is a black disc on the stove
        burner = sc.find('disc', near=stove)
        if burner is None:
            # Fallback: look for a small block on the stove that isn't the knob/mark
            # But we need to distinguish them. Burner is larger than mark.
            on_stove = [p for p in sc.all() if p != stove and p != pot and p.on == stove]
            if not on_stove:
                # If not on stove, just find the nearest disc/block
                burner = sc.find('disc', near=stove) or sc.find('block', near=stove, exclude=[stove])
        
        # Knob and Mark: blocks on the stove
        # The knob is larger than the mark.
        others = [p for p in sc.all() if p != stove and p != pot and p != burner]
        if len(others) >= 2:
            # Sort by size to distinguish knob from mark
            others_sorted = sorted(others, key=lambda p: p.length * p.width, reverse=True)
            knob = others_sorted[0]
            mark = others_sorted[1]
        elif len(others) == 1:
            # Only one block left; might be the knob or mark. 
            # This is a failure state for perception.
            return s.fail('perception: missing knob or mark')
        else:
            return s.fail('perception: missing knob and mark')

        # Final check for critical components
        if burner is None or knob is None or mark is None:
            return s.fail('perception: missing components')

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner is a disc on the stove; place_on handles centering.
        # Pot is a cup, so we place it on the burner.
        dest_pot = place_on(burner, pot)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob
    with step(r, 'turn_knob') as s:
        # Find current pointer angle
        # The pointer is the white nose. It's a protrusion of the knob.
        prots = protrusions(knob)
        if prots:
            # The nose is the protrusion sticking out furthest from the base center
            nose = max(prots, key=lambda p: np.linalg.norm(p.center - knob.center))
            curr_angle = np.arctan2(nose.center[1] - knob.center[1], 
                                    nose.center[0] - knob.center[0])
        else:
            # Fallback: the pointer is usually along the axis of the grip bar
            # For a round block, the az represents its general orientation.
            curr_angle = knob.az

        # Target angle is the direction from knob center to mark center
        target_angle = np.arctan2(mark.center[1] - knob.center[1], 
                                  mark.center[0] - knob.center[0])
        
        # Find the shortest rotation (the task says shorter way never passes end stop)
        diff = (target_angle - curr_angle + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob.
        # Use place_at to help pick_for plan a reachable top-down grasp.
        knob_place = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, knob_place)
        if held_knob is None:
            return s.fail(why)
            
        # To turn the knob, move the TCP in an arc around the knob center
        p_start = r.tcp()
        v_start = p_start[:2] - knob.center
        dist = np.linalg.norm(v_start)
        angle_start = np.arctan2(v_start[1], v_start[0])
        angle_end = angle_start + diff
        
        # Approximate the arc with several linear segments for smoothness
        n_steps = 8
        for i in range(1, n_steps + 1):
            u = i / n_steps
            angle_now = angle_start + u * diff
            p_now_xy = knob.center + dist * np.array([np.cos(angle_now), np.sin(angle_now)])
            
            # Maintain the grasp height and orientation relative to the base
            r.move_line(np.r_[p_now_xy, p_start[2]], p_start[3:], T=0.3)
            
        # Release the knob
        let_go(r, held_knob)

    return None

ACTION: TEST
