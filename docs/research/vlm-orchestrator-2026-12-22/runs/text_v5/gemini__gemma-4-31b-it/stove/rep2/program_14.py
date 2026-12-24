from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception:
       - Identify the pot (cup), the stove (largest block), the burner (disc), and the knob (block).
       - Use RGB data to find the red mark and the white pointer nose on the knob.
    2. Pot Placement:
       - Move the pot to the burner center using pick_for and put.
    3. Knob Rotation:
       - Calculate the current pointer angle and the target angle of the mark.
       - Grasp the knob and rotate it by the shortest angular distance.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify Pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Identify Stove (largest block)
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        # The stove is the largest block on the table
        blocks.sort(key=lambda p: (p.length * p.width) if (p.length and p.width) else 0, reverse=True)
        stove = blocks[0]
        
        # 3. Identify Burner (disc near stove)
        burner = sc.find('disc', near=stove)
        if burner is None:
            # Fallback: find black cluster on the stove
            P = sc.P
            rgb = sc.rgb
            mask = (P[:, 0] >= stove.center[0] - stove.length/2 - 0.02) & \
                   (P[:, 0] <= stove.center[0] + stove.length/2 + 0.02) & \
                   (P[:, 1] >= stove.center[1] - stove.width/2 - 0.02) & \
                   (P[:, 1] <= stove.center[1] + stove.width/2 + 0.02)
            P_s, rgb_s = P[mask], rgb[mask]
            if len(P_s) == 0: return s.fail('perception')
            black_mask = (rgb_s[:, 0] < 60) & (rgb_s[:, 1] < 60) & (rgb_s[:, 2] < 60)
            black_pts = P_s[black_mask]
            if len(black_pts) < 10: return s.fail('perception')
            burner_center = np.mean(black_pts[:, :2], axis=0)
            burner_top = stove.top + 0.003
        else:
            burner_center = burner.center
            burner_top = burner.top

        # 4. Identify Knob (block near stove, not the stove itself)
        knob = sc.find('block', near=stove, exclude=[stove])
        if knob is None:
            # Fallback: dark grey points taller than stove
            P = sc.P
            rgb = sc.rgb
            mask = (P[:, 0] >= stove.center[0] - stove.length/2 - 0.02) & \
                   (P[:, 0] <= stove.center[0] + stove.length/2 + 0.02) & \
                   (P[:, 1] >= stove.center[1] - stove.width/2 - 0.02) & \
                   (P[:, 1] <= stove.center[1] + stove.width/2 + 0.02)
            P_s, rgb_s = P[mask], rgb[mask]
            knob_mask = (rgb_s[:, 0] < 110) & (abs(rgb_s[:, 0] - rgb_s[:, 1]) < 30) & (P_s[:, 2] > stove.top + 0.005)
            knob_pts = P_s[knob_mask]
            if len(knob_pts) < 5: return s.fail('perception')
            knob_center = np.mean(knob_pts[:, :2], axis=0)
        else:
            knob_center = knob.center
        
        # 5. Identify Mark (Red points)
        P = sc.P
        rgb = sc.rgb
        # Mask points on the stove surface
        mask = (P[:, 0] >= stove.center[0] - stove.length/2 - 0.05) & \
               (P[:, 0] <= stove.center[0] + stove.length/2 + 0.05) & \
               (P[:, 1] >= stove.center[1] - stove.width/2 - 0.05) & \
               (P[:, 1] <= stove.center[1] + stove.width/2 + 0.05)
        P_s, rgb_s = P[mask], rgb[mask]
        red_mask = (rgb_s[:, 0] > 100) & (rgb_s[:, 0] > rgb_s[:, 1] + 40) & (rgb_s[:, 0] > rgb_s[:, 2] + 40)
        red_pts = P_s[red_mask]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(red_pts[:, :2], axis=0)
        
        # 6. Identify Pointer Nose (White points on the knob)
        # Mask points near the knob center
        knob_dist_mask = np.linalg.norm(P_s[:, :2] - knob_center, axis=1) < 0.05
        P_k, rgb_k = P_s[knob_dist_mask], rgb_s[knob_dist_mask]
        white_mask = (rgb_k[:, 0] > 160) & (rgb_k[:, 1] > 160) & (rgb_k[:, 2] > 160)
        white_pts = P_k[white_mask]
        if len(white_pts) < 5:
            # Fallback: find the point furthest from knob center that is likely part of the knob
            knob_pts_only = P_s[(rgb_s[:, 0] < 130) & (abs(rgb_s[:, 0] - rgb_s[:, 1]) < 50) & (P_s[:, 2] > stove.top + 0.005)]
            if len(knob_pts_only) == 0: return s.fail('perception')
            nose_center = knob_pts_only[np.argmax(np.linalg.norm(knob_pts_only[:, :2] - knob_center, axis=1))][:2]
        else:
            nose_center = white_pts[np.argmax(np.linalg.norm(white_pts[:, :2] - knob_center, axis=1))][:2]

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
        dest_pot = place_at(burner_center, z=burner_top)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Phase 2: Turn Knob to Mark
    with step(r, 'turn_knob') as s:
        # Calculate angular difference
        curr_dir = nose_center - knob_center
        target_dir = mark_center - knob_center
        curr_phi = math.atan2(curr_dir[1], curr_dir[0])
        target_phi = math.atan2(target_dir[1], target_dir[0])
        delta_phi = (target_phi - curr_phi + math.pi) % (2 * math.pi) - math.pi
        
        # Grasp the knob base. Use a dummy place for pick_for
        knob_place = place_at(knob_center, z=stove.top)
        held_knob, why = pick_for(r, knob, knob_place)
        if held_knob is None:
            return s.fail(why)
        
        # We are now holding the knob. Let's rotate it.
        p_start = r.tcp()
        rel_vec_xy = p_start[:2] - knob_center
        initial_az = held_knob.plan.az
        
        num_steps = 12
        for i in range(1, num_steps + 1):
            theta = delta_phi * (i / num_steps)
            cos_t, sin_t = math.cos(theta), math.sin(theta)
            rot_mat_2d = np.array([[cos_t, -sin_t], [sin_t, cos_t]])
            new_rel_xy = rot_mat_2d @ rel_vec_xy
            
            target_p = np.r_[knob_center[0] + new_rel_xy[0], knob_center[1] + new_rel_xy[1], p_start[2]]
            target_R = topdown_R(initial_az + theta)
            r.move_line(target_p, target_R, T=0.2)
            
        r.open(0.06)
        r.home()

    return None
