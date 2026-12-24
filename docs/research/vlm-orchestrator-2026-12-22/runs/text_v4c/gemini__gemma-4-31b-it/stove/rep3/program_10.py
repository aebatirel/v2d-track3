from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Pot: open cylinder -> 'cup'
        pot = sc.find('cup')
        
        # Burner: black disc -> 'disc'
        burner = sc.find('disc')
        
        # Stove, Knob, and Mark
        # Stove is a slab (tray or block). 
        # Mark is a tiny dot (might be 'block').
        # Knob is a base with a bar (might be 'block').
        stove = sc.find('tray')
        all_blocks = sc.all('block')
        
        if pot is None or burner is None:
            return s.fail('perception')
        
        # If stove wasn't a tray, it's the largest block
        if stove is None:
            if not all_blocks:
                return s.fail('perception')
            # Sort blocks by radius/size to distinguish stove, knob, mark
            blocks_sorted = sorted(all_blocks, key=lambda b: b.radius)
            stove = blocks_sorted[-1]
            # Remaining blocks: knob and mark
            remaining = blocks_sorted[:-1]
        else:
            remaining = all_blocks
            
        if len(remaining) < 2:
            # We expect at least a knob and a mark as blocks if they are detected
            # Fallback: maybe only the knob was detected as a block? 
            # But we need the mark's position to turn the knob.
            # If they aren't 'block' parts, we're in trouble without RGB mapping.
            # Let's assume they are detected as blocks for now.
            return s.fail('perception')
            
        # Sort remaining by size: smallest is mark, largest is knob
        rem_sorted = sorted(remaining, key=lambda b: b.radius)
        mark = rem_sorted[0]
        knob = rem_sorted[-1]
        
        # Find the pointer direction: the part of the knob furthest from center 
        # and near the top.
        if knob.P is None or len(knob.P) == 0:
            return s.fail('perception')
        
        # The pointer is a white nose sticking out from the rim.
        # It's the point furthest from the center among those at the top.
        knob_center = np.array(knob.center)
        top_pts = [p for p in knob.P if p[2] > knob.top - 0.005]
        if not top_pts:
            top_pts = knob.P # fallback
            
        furthest_pt = None
        max_d = -1
        for p in top_pts:
            d = np.linalg.norm(np.array(p[:2]) - knob_center)
            if d > max_d:
                max_d = d
                furthest_pt = p
        
        if furthest_pt is None:
            return s.fail('perception')
            
        pointer_center = np.array(furthest_pt[:2])
        
        s.note(burner=burner.center, mark=mark.center, knob=knob.center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Place the pot's underside on top of the burner.
        # reference point is middle of underside.
        dest = place_at(burner.center, z=burner.top)
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Current pointer azimuth relative to knob center
        curr_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        # Target mark azimuth relative to knob center
        target_az = math.atan2(mark.center[1] - knob_center[1], mark.center[0] - knob_center[0])
        delta_theta = wrap(target_az - curr_az)
        s.note(delta_theta=delta_theta)
        
        # Grasp the knob by its grip bar.
        # Grip bar is along the pointer direction (roughly). 
        # Jaws should be perpendicular to the bar.
        grasp_az = curr_az + math.pi/2
        
        # Knob height is approx base (6mm) + bar (15mm) = 21mm.
        # Use knob.top for the grasp height.
        plan = plan_grasp(r, center=knob_center, width=knob.radius * 2.2, top=knob.top, z=stove.top, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Get current TCP position to maintain distance during turn
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_center
        z_tcp = p_start[2]
        
        # Move in an arc to the target azimuth
        num_steps = 12
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_center[0] + v_rot[0], knob_center[1] + v_rot[1], z_tcp])
            # Keep orientation tangential to the arc
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.4)
            
        let_go(r, held_knob)

    return None

