from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        # Ensure the arm is folded to get a clear look
        r.home()
        sc = see(r)
        
        # The pot is an open cylinder, identified as a 'cup'
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception: pot not found')
        
        # The stove is a flat slab, likely 'tray' or the largest 'block'
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception: stove not found')
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # Identify burner, knob, and mark from the remaining parts
        # We look for any part that isn't the stove or pot
        others = [p for p in sc.parts if p != stove and p != pot]
        
        # The burner is a black disc (likely 'disc' or 'block')
        burner = sc.find('disc', near=stove)
        if burner is None:
            # Fallback: look for the largest block on the stove that isn't the stove itself
            blocks_on_stove = [p for p in others if p.kind == 'block']
            if blocks_on_stove:
                # The knob is usually a block, the burner could be seen as one too
                # We'll check for a 'disc' first, then fallback to the largest available 'other'
                # that looks like a burner (radius 3-3.5cm)
                for p in others:
                    if p.radius > 0.025 and p.radius < 0.04:
                        burner = p
                        break
        
        if burner is None and others:
            # If we still can't find the burner, we try the largest remaining part on the stove
            # but it might be the knob. This is risky.
            burner = max(others, key=lambda p: p.radius if p.radius else 0)
        
        if burner is None:
            return s.fail('perception: burner not found')
            
        # The knob is a block on the stove.
        # It should be different from the burner and stove.
        knobs = [p for p in others if p != burner and p.kind == 'block']
        if not knobs:
            # If no blocks, maybe the knob was seen as a disc?
            knobs = [p for p in others if p != burner]
        
        if not knobs:
            return s.fail('perception: knob not found')
        
        # The knob is typically close to the front edge.
        # Since we don't have the front edge exactly, we take the one nearest to the base
        # or just the largest block remaining.
        knob = min(knobs, key=lambda p: np.linalg.norm(p.center))
        
        # The mark is a small red dot (likely 'block' or 'disc')
        marks = [p for p in others if p != burner and p != knob]
        if not marks:
            return s.fail('perception: mark not found')
        
        # The mark is the smallest of the remaining parts.
        mark = min(marks, key=lambda p: p.radius if p.radius else p.width)

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Place the pot directly on top of the burner
        dest_pot = place_on(burner, pot, depth=0.0, gap=0.0)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the red mark
    with step(r, 'turn_knob') as s:
        # The pointer (nose) is at one end of the grip bar (knob's axis).
        # The pointer starts near OFF (direction towards the arm base).
        # Approximate OFF direction as vector from stove center to base.
        off_dir = -stove.center / (np.linalg.norm(stove.center) + 1e-6)
        
        # The knob is a block; its long axis is knob.axis.
        # The pointer is either knob.axis or -knob.axis.
        knob_axis = knob.axis
        if np.dot(knob_axis, off_dir) > np.dot(-knob_axis, off_dir):
            pointer_dir = knob_axis
        else:
            pointer_dir = -knob_axis
            
        # Target direction is from the knob center to the mark.
        target_vec = mark.center - knob.center
        target_dir = target_vec / (np.linalg.norm(target_vec) + 1e-6)
        
        # Calculate rotation angle.
        curr_angle = math.atan2(pointer_dir[1], pointer_dir[0])
        target_angle = math.atan2(target_dir[1], target_dir[0])
        diff = target_angle - curr_angle
        # Normalize to (-pi, pi].
        diff = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(diff) < 0.05: # Already aligned.
            return None

        # Grasp the knob. Use a dummy place to get a stable top-down grasp.
        # The knob is small, so pick_for should work.
        dummy_place = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dummy_place)
        if held_knob is None:
            return s.fail(why)
            
        # Perform arc movement to rotate the knob.
        # We move the TCP in a circle around the knob's axis.
        p_start = r.tcp()
        v_start = p_start[:2] - knob.center
        r_dist = np.linalg.norm(v_start)
        theta_start = math.atan2(v_start[1], v_start[0])
        
        # we rotate the knob by diff radians. 
        # The TCP must move by the same angle.
        n_steps = 20
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta_start + u * diff
            p_xy = knob.center + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Maintain a top-down orientation while moving in the arc.
            r.move_line(np.r_[p_xy, p_start[2]], topdown_R(theta), T=0.15)
        
        # Release and clear.
        r.open(0.05)
        r.move_line(p_start + [0, 0, 0.05], topdown_R(0), T=0.3)

    r.home()
    return None

