from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The pot is an open cylinder, identified as a 'cup'
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception: pot not found')
        
        # The stove is a flat slab, identified as a 'tray' or the largest 'block'
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception: stove not found')
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # The burner is a black disc on the stove top
        burner = sc.find('disc')
        if burner is None:
            return s.fail('perception: burner not found')
            
        # The knob is a block on the stove, smaller than the stove itself
        knob = sc.find('block', near=stove, exclude=[stove])
        if knob is None:
            return s.fail('perception: knob not found')
        
        # The mark is a small red dot on the stove top, likely seen as a small block or disc
        # We look for the smallest part near the knob that isn't the stove or the knob itself
        all_small = sc.all('block') + sc.all('disc')
        candidates = [p for p in all_small if p not in [stove, knob]]
        if not candidates:
            return s.fail('perception: mark not found')
        mark = min(candidates, key=lambda p: p.radius if p.kind == 'disc' else p.width)

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner top is where the pot's bottom should rest
        dest_pot = place_at(burner.center, z=burner.top)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the red mark
    with step(r, 'turn_knob') as s:
        # The pointer (nose) is at one end of the grip bar (the knob's long axis).
        # The pointer starts near OFF (towards the arm base).
        off_dir = -stove.center / np.linalg.norm(stove.center)
        knob_axis = knob.axis # Long axis of the block
        
        # Determine which end of the axis is the pointer
        if np.dot(knob_axis, off_dir) > np.dot(-knob_axis, off_dir):
            pointer_dir = knob_axis
        else:
            pointer_dir = -knob_axis
            
        # Target direction is from the knob center to the mark
        target_vec = mark.center - knob.center
        target_dir = target_vec / np.linalg.norm(target_vec)
        
        # Calculate rotation angle (diff)
        curr_angle = math.atan2(pointer_dir[1], pointer_dir[0])
        target_angle = math.atan2(target_dir[1], target_dir[0])
        diff = target_angle - curr_angle
        # Normalize to (-pi, pi]
        diff = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(diff) < 0.05: # Already aligned
            return None

        # Grasp the knob. Use a dummy place to get a stable top-down grasp.
        dummy_place = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dummy_place)
        if held_knob is None:
            return s.fail(why)
            
        # Perform arc movement to rotate the knob
        p_start = r.tcp()
        v_start = p_start[:2] - knob.center
        r_dist = np.linalg.norm(v_start)
        theta_start = math.atan2(v_start[1], v_start[0])
        
        n_steps = 15
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta_start + u * diff
            p_xy = knob.center + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Move TCP in an arc, keeping the gripper orientation tangential
            r.move_line(np.r_[p_xy, p_start[2]], topdown_R(theta), T=0.2)
        
        # Release and clear
        r.open(0.05)
        r.move_line(p_start + [0, 0, 0.05], topdown_R(0), T=0.3)

    r.home()
    return None

