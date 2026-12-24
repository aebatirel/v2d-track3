from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    
    Plan:
    1. Identify the pot (cup), the burner (disc/round block), the stove (tray/block), 
       the knob (block), and the mark (block).
    2. Place the pot on the burner.
    3. Determine the current pointer angle of the knob (using its protrusion).
    4. Determine the target angle (towards the mark).
    5. Pick the knob and rotate it in an arc to the target angle.
    """
    
    # 1. Perception Phase
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        
        # Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception: pot not found')
        
        # Find the burner: it's a black disc.
        # Try 'disc' first, then a round 'block' of approx 3cm radius.
        burner = sc.find('disc')
        if burner is None:
            all_blocks = sc.all('block')
            for b in all_blocks:
                if b.box and b.box.shape == 'round' and 0.025 < b.radius < 0.04:
                    burner = b
                    break
        if burner is None:
            return s.fail('perception: burner not found')
        
        # Find the stove, knob, and mark among the blocks.
        # The stove is the largest block.
        # The knob is a mid-sized block (approx 3cm).
        # The mark is the smallest block (approx 0.6cm).
        all_blocks = sc.all('block')
        # Filter out the burner if it was a block
        others = [b for b in all_blocks if b != burner]
        others.sort(key=lambda b: b.length * b.width, reverse=True)
        
        if len(others) < 3:
            # Maybe the stove was a 'tray'
            stove_tray = sc.find('tray')
            if stove_tray:
                others.insert(0, stove_tray) # Put it at the top as stove
            else:
                return s.fail('perception: missing stove, knob, or mark')
        
        stove = others[0]
        # Identify knob and mark from the remaining blocks
        knob_candidates = others[1:]
        # The knob is the larger one among the remaining small blocks
        knob_candidates.sort(key=lambda b: b.length * b.width, reverse=True)
        if len(knob_candidates) < 2:
            return s.fail('perception: knob or mark not found')
        
        knob = knob_candidates[0]
        mark = knob_candidates[1]
        
        # Verify the knob has a protrusion for the pointer
        prots = protrusions(knob)
        if not prots:
            # Try to find the pointer protrusion if the knob is a block
            # If no protrusions, the task may be harder, but we assume it exists.
            s.note("Warning: No protrusions found on knob")
        
        # The pointer is the furthest protrusion or we use the box's default axis
        # For this toy stove, the pointer is a white nose sticking out.
        # We'll use the first protrusion as the pointer direction.
        pointer_feature = prots[0] if prots else None

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Use place_on to center the pot on the burner disc.
        dest_pot = place_on(burner, pot)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the red mark
    with step(r, 'turn_knob') as s:
        # Current pointer angle
        if pointer_feature:
            p_dir = pointer_feature.center - knob.center
        else:
            # Fallback: Use the knob's long axis (u vector)
            p_dir = knob.axis
        
        curr_az = math.atan2(p_dir[1], p_dir[0])
        
        # Target angle (from knob center to mark center)
        m_dir = mark.center - knob.center
        target_az = math.atan2(m_dir[1], m_dir[0])
        
        # Calculate the shortest rotation
        diff = target_az - curr_az
        diff = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(diff) < 0.05:
            s.note("knob already aligned")
            return None

        # Grasp the knob
        # Create a dummy place for picking the knob (at its top)
        knob_place = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, knob_place)
        if held_knob is None:
            return s.fail(why)
            
        # Movement in an arc
        # Current TCP position provides the radius and starting angle
        p_start = r.tcp()
        v_start = p_start[:2] - knob.center
        r_dist = np.linalg.norm(v_start)
        theta_start = math.atan2(v_start[1], v_start[0])
        
        # we rotate the knob by diff radians
        n_steps = 12
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta_start + u * diff
            p_xy = knob.center + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Maintain a tangential orientation for the gripper
            r.move_line(np.r_[p_xy, p_start[2]], topdown_R(theta + math.pi/2), T=0.2)
        
        # Release and clear
        r.open(0.05)
        r.move_line(p_start + [0, 0, 0.05], topdown_R(0), T=0.3)

    r.home()
    return None

