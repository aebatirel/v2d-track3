from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception:
       - Identify the pot (cup).
       - Identify the stove (likely seen as a tray or a block).
       - Use RGB analysis on the stove's surface to find the burner (black), 
         the mark (red), the knob (dark grey), and the pointer nose (white).
    2. Pot Placement:
       - Place the pot on the burner using pick_for and put.
    3. Knob Rotation:
       - Calculate the current pointer angle and the target mark angle.
       - Grasp the knob and rotate it along an arc to align the pointer with the mark.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify Pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Identify Stove (fits 'tray' description better: low, long, wide)
        stove = sc.find('tray')
        if stove is None:
            # Fallback to largest block if tray not found
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda p: (p.length * p.width) if (p.length and p.width) else 0, reverse=True)
            stove = blocks[0]
        
        # Use the stove's dimensions to filter points on its surface
        P = sc.P
        rgb = sc.rgb
        # Footprint of the stove (with small margin)
        mask_stove = (P[:, 0] >= stove.center[0] - stove.length/2 - 0.02) & \
                     (P[:, 0] <= stove.center[0] + stove.length/2 + 0.02) & \
                     (P[:, 1] >= stove.center[1] - stove.width/2 - 0.02) & \
                     (P[:, 1] <= stove.center[1] + stove.width/2 + 0.02)
        P_s, rgb_s = P[mask_stove], rgb[mask_stove]
        
        if len(P_s) == 0:
            return s.fail('perception')

        # 3. Find Burner (Black disc)
        # Black points: Low intensity in all channels
        black_mask = (rgb_s[:, 0] < 70) & (rgb_s[:, 1] < 70) & (rgb_s[:, 2] < 70)
        black_pts = P_s[black_mask]
        if len(black_pts) < 20:
            return s.fail('perception')
        burner_center = np.mean(black_pts[:, :2], axis=0)
        burner_top = stove.top + 0.003

        # 4. Find Mark (Red dot)
        # Red points: High R, low G and B
        red_mask = (rgb_s[:, 0] > 120) & (rgb_s[:, 0] > rgb_s[:, 1] + 50) & (rgb_s[:, 0] > rgb_s[:, 2] + 50)
        red_pts = P_s[red_mask]
        if len(red_pts) < 10:
            return s.fail('perception')
        mark_center = np.mean(red_pts[:, :2], axis=0)

        # 5. Find Knob (Dark grey, taller than stove)
        # Dark grey points taller than stove.top + 5mm
        grey_mask = (rgb_s[:, 0] < 130) & (abs(rgb_s[:, 0] - rgb_s[:, 1]) < 40) & \
                    (abs(rgb_s[:, 0] - rgb_s[:, 2]) < 40) & (P_s[:, 2] > stove.top + 0.005)
        grey_pts = P_s[grey_mask]
        if len(grey_pts) < 20:
            return s.fail('perception')
        knob_center = np.mean(grey_pts[:, :2], axis=0)

        # 6. Find Pointer Nose (White points on the knob)
        # Filter points near the knob center first
        knob_dist_mask = np.linalg.norm(P_s[:, :2] - knob_center, axis=1) < 0.05
        P_k, rgb_k = P_s[knob_dist_mask], rgb_s[knob_dist_mask]
        white_mask = (rgb_k[:, 0] > 160) & (rgb_k[:, 1] > 160) & (rgb_k[:, 2] > 160)
        white_pts = P_k[white_mask]
        if len(white_pts) < 10:
            # Fallback: point on the knob furthest from the center (roughly the nose)
            knob_only_mask = (rgb_k[:, 0] < 140) & (P_k[:, 2] > stove.top + 0.005)
            pts_on_knob = P_k[knob_only_mask]
            if len(pts_on_knob) == 0: return s.fail('perception')
            nose_center = pts_on_knob[np.argmax(np.linalg.norm(pts_on_knob[:, :2] - knob_center, axis=1))][:2]
        else:
            # Pointer nose is the white point furthest from the knob axis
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
        # Calculate angular difference between pointer and mark
        curr_dir = nose_center - knob_center
        target_dir = mark_center - knob_center
        curr_phi = math.atan2(curr_dir[1], curr_dir[0])
        target_phi = math.atan2(target_dir[1], target_dir[0])
        delta_phi = (target_phi - curr_phi + math.pi) % (2 * math.pi) - math.pi
        
        # Find the knob object for pick_for
        knob_obj = sc.find('block', near=knob_center, within=0.05)
        if knob_obj is None:
            return s.fail('perception')

        # Grasp the knob. Use a place that targets the center.
        knob_place = place_at(knob_center, z=stove.top)
        held_knob, why = pick_for(r, knob_obj, knob_place)
        if held_knob is None:
            return s.fail(why)
        
        # Execute the rotation in an arc
        p_start = r.tcp()
        rel_vec_xy = p_start[:2] - knob_center
        initial_az = held_knob.plan.az
        
        # Use several small segments for the arc
        num_steps = 15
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

ACTION: TEST
