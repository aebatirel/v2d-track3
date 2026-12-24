from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    
    Pot: 'cup'
    Burner: 'disc' (black, 6-7cm across)
    Stove: 'tray' or 'block' (largest)
    Knob: 'block' (small, on stove)
    Mark: Red dot on stove
    """

    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        burner = sc.find('disc')
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                stove = max(blocks, key=lambda b: b.radius)

        if pot is None or burner is None or stove is None:
            return s.fail('perception')

        # Find the knob: it's a block on the stove, distinct from the stove itself
        knob = None
        for b in sc.all('block'):
            if b == stove:
                continue
            # Knob is near the stove center
            if np.linalg.norm(np.array(b.center) - np.array(stove.center)) < 0.15:
                knob = b
                break
        
        if knob is None:
            # Fallback: just find any block near stove
            knob = sc.find('block', near=stove.center, exclude=(stove,))

        if knob is None:
            return s.fail('perception')

        # Locate Mark and Pointer using RGB image
        rgb, P_filtered = r.look()
        H, W, _ = rgb.shape
        
        # Red Mark
        red_mask = (rgb[:, :, 0] > 140) & (rgb[:, :, 1] < 110) & (rgb[:, :, 2] < 110)
        red_indices = np.where(red_mask)
        if len(red_indices[0]) > 0:
            # Use sc.P_all to get 3D coordinates if possible
            P_all = sc.P_all
            # The mapping in this sim: P_all[v * W + u] corresponds to rgb[v, u]
            mark_pts = []
            for v, u in zip(red_indices[0], red_indices[1]):
                idx = v * W + u
                if idx < len(P_all):
                    pt = P_all[idx]
                    # Ensure the point is on the stove surface
                    if abs(pt[2] - stove.top) < 0.02:
                        mark_pts.append(pt[:2])
            if mark_pts:
                mark_center = np.mean(mark_pts, axis=0)
            else:
                # Fallback: just use the center of red pixels and project crudely
                # Or use the knob and stove logic to guess
                mark_center = np.array(knob.center) + 0.05 * np.array([1, 0])
        else:
            mark_center = np.array(knob.center) + 0.05 * np.array([1, 0])

        # Pointer (White nose)
        white_mask = (rgb[:, :, 0] > 180) & (rgb[:, :, 1] > 180) & (rgb[:, :, 2] > 180)
        white_indices = np.where(white_mask)
        if len(white_indices[0]) > 0:
            P_all = sc.P_all
            white_pts = []
            for v, u in zip(white_indices[0], white_indices[1]):
                idx = v * W + u
                if idx < len(P_all):
                    pt = P_all[idx]
                    # Filter points near the knob
                    if np.linalg.norm(pt[:2] - np.array(knob.center)) < 0.05:
                        white_pts.append(pt[:2])
            if white_pts:
                pointer_center = np.mean(white_pts, axis=0)
            else:
                pointer_center = np.array(knob.center) + 0.02 * np.array([1, 0])
        else:
            pointer_center = np.array(knob.center) + 0.02 * np.array([1, 0])

        s.note(burner=burner.center, knob=knob.center, mark=mark_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall.
        burner_top = stove.top + 0.003
        dest = place_at(burner.center, z=burner_top)
        
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        knob_xy = np.array(knob.center)
        
        # Current pointer azimuth
        curr_az = math.atan2(pointer_center[1] - knob_xy[1], pointer_center[0] - knob_xy[0])
        # Target azimuth
        target_az = math.atan2(mark_center[1] - knob_xy[1], mark_center[0] - knob_xy[0])
        
        delta_theta = wrap(target_az - curr_az)
        
        # Grasp the knob. Jaws square to the bar (pointer).
        grasp_az = curr_az + math.pi/2
        knob_top = stove.top + 0.021
        
        # Use standard plan_grasp for the knob block
        plan = plan_grasp(r, center=knob_xy, width=0.03, top=knob_top, z=stove.top, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Rotate the knob
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_xy
        z_tcp = p_start[2]
        
        num_steps = 10
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_xy[0] + v_rot[0], knob_xy[1] + v_rot[1], z_tcp])
            # Maintain tangential orientation
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.4)
            
        let_go(r, held_knob)

    return None

ACTION: TEST
