from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        
        # Pot: open cylinder -> 'cup'
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception: pot not found')
        
        # Stove: low, long, wide slab -> 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception: stove not found')
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # Burner: black disc on stove top. 
        # Based on previous failures, it might be a 'disc' or a 'block'.
        # We look for a part that is on the stove or near it.
        burner = sc.find('disc', near=stove)
        if burner is None:
            # Fallback: find a block on the stove that fits the burner size (r ~ 3cm)
            others = [p for p in sc.parts if p != stove and p != pot]
            for p in others:
                if p.kind == 'block' and 0.025 < p.radius < 0.04:
                    burner = p
                    break
        
        if burner is None:
            # Final fallback: largest part on the stove that isn't the stove itself
            others = [p for p in sc.parts if p != stove and p != pot]
            if not others:
                return s.fail('perception: burner not found')
            burner = max(others, key=lambda p: p.radius if p.radius else 0)
        
        # Knob: a block on the stove, near the front edge.
        # It's separate from the burner and stove.
        knobs = [p for p in sc.parts if p != stove and p != pot and p != burner and p.kind == 'block']
        if not knobs:
            knobs = [p for p in sc.parts if p != stove and p != pot and p != burner]
        
        if not knobs:
            return s.fail('perception: knob not found')
        
        # The knob is typically closer to the robot base than the burner.
        knob = min(knobs, key=lambda p: np.linalg.norm(p.center))
        
        # Mark: small red dot on the stove top.
        marks = [p for p in sc.parts if p != stove and p != pot and p != burner and p != knob]
        if not marks:
            return s.fail('perception: mark not found')
        
        # The mark is the smallest remaining part.
        mark = min(marks, key=lambda p: p.radius if p.radius else p.width)

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Place the pot on top of the burner
        dest_pot = place_on(burner, pot, depth=0.0, gap=0.0)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the red mark
    with step(r, 'turn_knob') as s:
        # Target direction is from knob center to mark center.
        target_vec = mark.center - knob.center
        target_dir = target_vec / (np.linalg.norm(target_vec) + 1e-6)
        
        # The pointer (nose) is at one end of the grip bar (knob's axis).
        # Initially, the pointer points towards the front edge (roughly -stove.center).
        off_dir = -stove.center / (np.linalg.norm(stove.center) + 1e-6)
        
        # The knob's axis is provided by the block's axis.
        # The pointer is the one of {axis, -axis} closest to off_dir.
        knob_axis = knob.axis
        if np.dot(knob_axis, off_dir) > np.dot(-knob_axis, off_dir):
            pointer_dir = knob_axis
        else:
            pointer_dir = -knob_axis
            
        # Calculate rotation angle from pointer to target.
        curr_angle = math.atan2(pointer_dir[1], pointer_dir[0])
        target_angle = math.atan2(target_dir[1], target_dir[0])
        diff = target_angle - curr_angle
        diff = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(diff) < 0.05:
            return None

        # Use a dummy place to get a stable top-down grasp of the knob.
        dummy_place = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dummy_place)
        if held_knob is None:
            return s.fail(why)
            
        # Rotate the knob by moving the TCP in an arc.
        p_start = r.tcp()
        v_start = p_start[:2] - knob.center
        r_dist = np.linalg.norm(v_start)
        theta_start = math.atan2(v_start[1], v_start[0])
        
        # Arc movement to rotate the knob.
        n_steps = 15
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta_start + u * diff
            p_xy = knob.center + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Rotate the wrist to keep the gripper tangent to the arc.
            r.move_line(np.r_[p_xy, p_start[2]], topdown_R(theta), T=0.15)
        
        r.open(0.05)
        r.move_line(p_start + [0, 0, 0.05], topdown_R(0), T=0.3)

    r.home()
    return None

