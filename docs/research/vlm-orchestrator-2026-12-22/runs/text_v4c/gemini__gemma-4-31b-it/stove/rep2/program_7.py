from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Plan:
    1. Perception:
       - Find the pot (cup) and stove (tray).
       - Identify the red mark and white pointer using color masks.
       - Identify the burner and knob as dark clusters on the stove top.
    2. Placing the pot:
       - Place the pot centered on the burner at the correct height.
    3. Turning the knob:
       - Determine current pointer angle and target mark angle.
       - Plan a tangential grasp on the knob's grip bar.
       - Use a circular path (r.follow) to rotate the knob to the mark.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find the pot and the stove
        pot = sc.find('cup')
        stove = sc.find('tray')
        if pot is None or stove is None:
            return s.fail('perception')
        
        P_all = np.array(sc.P)
        rgb_all = np.array(sc.rgb)
        
        # 2. Color masking
        # Red: High Red, significantly higher than Green and Blue
        red_mask = (rgb_all[:, 0] > 150) & (rgb_all[:, 0] > rgb_all[:, 1] + 50) & (rgb_all[:, 0] > rgb_all[:, 2] + 50)
        # White: All channels high
        white_mask = (rgb_all[:, 0] > 200) & (rgb_all[:, 1] > 200) & (rgb_all[:, 2] > 200)
        # Dark: All channels low (to find burner and knob)
        dark_mask = (rgb_all[:, 0] < 110) & (rgb_all[:, 1] < 110) & (rgb_all[:, 2] < 110)
        
        # 3. Find the red mark
        red_pts = P_all[red_mask][:, :2]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)
        
        # 4. Find the stove-top dark objects (Burner and Knob)
        # Mask points that are within the footprint of the stove
        stove_center = np.array(stove.center)
        stove_half_len = stove.length / 2
        stove_half_wid = stove.width / 2
        # Approximate box for the stove top
        dist_x = np.abs(P_all[:, 0] - stove_center[0])
        dist_y = np.abs(P_all[:, 1] - stove_center[1])
        on_stove_mask = (dist_x < stove_half_len + 0.02) & (dist_y < stove_half_wid + 0.02)
        
        dark_on_stove = P_all[dark_mask & on_stove_mask][:, :2]
        if len(dark_on_stove) < 20:
            return s.fail('perception')
        
        # 5. Identify Knob vs Burner using white pointer
        white_pts = P_all[white_mask][:, :2]
        if len(white_pts) < 5:
            return s.fail('perception')
        
        # The knob is the dark cluster nearest to the white points
        dist_to_white = np.linalg.norm(dark_on_stove[:, None, :] - white_pts[0], axis=2)
        knob_pts = dark_on_stove[np.min(dist_to_white, axis=1) < 0.05]
        if len(knob_pts) < 10:
            return s.fail('perception')
        knob_xy = np.mean(knob_pts, axis=0)
        
        # The burner is the dark cluster furthest from the white points
        burner_pts = dark_on_stove[~ (np.linalg.norm(dark_on_stove - knob_xy, axis=1) < 0.06)]
        if len(burner_pts) < 10:
            return s.fail('perception')
        burner_xy = np.mean(burner_pts, axis=0)
        
        # 6. Find the pointer nose (white point furthest from knob center)
        dist_white_knob = np.linalg.norm(white_pts - knob_xy, axis=1)
        pointer_xy = white_pts[np.argmax(dist_white_knob)]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner is 3mm above stove top.
        # The reference point (underside) of the pot should be at stove.top + 0.003.
        z_dest = stove.top + 0.003
        dest = place_at(burner_xy, z=z_dest, gap=0.001)
        
        held, why = pick_for(r, pot, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 2: Turn the knob ---
    with step(r, 'turn_knob') as s:
        C = knob_xy
        P_ptr = pointer_xy
        P_mark = mark_xy
        
        # Current and target angles (rad) relative to C
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest angular distance
        diff = wrap(theta_target - theta_curr)
        
        if abs(diff) < 0.05:
            s.note(status='already_aligned')
            return None

        # The grip bar is aligned with the pointer axis.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Grasp slightly off-center on the bar towards the pointer
        G = C + 0.012 * u_ptr
        
        # Height: Stove top + knob base (6mm) + half bar height (~7mm)
        z_grasp = stove.top + 0.013
        # Gripper azimuth perpendicular to the pointer axis to pinch the bar
        az_grasp = theta_curr + np.pi/2
        
        # Plan grasp for the bar (width ~7mm, length ~21mm)
        plan = plan_grasp(r, G, 0.007, 0.021, z=z_grasp, az=az_grasp)
        
        # Approach, grab, and rotate
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Circular path for rotation
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.012 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and home
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

