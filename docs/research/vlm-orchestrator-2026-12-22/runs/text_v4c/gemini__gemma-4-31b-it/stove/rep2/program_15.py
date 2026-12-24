from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Place the pot on the burner of a toy stove, and turn the stove's knob 
    until its pointer points at the red mark.
    """
    # 1. Perception Phase
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        
        # Identify the Pot
        pot = sc.find('cup')
        # Identify the Burner
        burner = sc.find('disc')
        # Identify the Stove (largest block or tray)
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or burner is None or stove is None:
            return s.fail('perception')
        
        S_top = stove.top
        burner_xy = burner.center
        burner_z = burner.top

        # Use point cloud and RGB to find the red mark and the knob
        P = sc.P
        rgb = sc.rgb
        
        # Filter points on the stove top (approximately)
        mask_stove = (P[:, 2] > S_top - 0.005) & (P[:, 2] < S_top + 0.03)
        P_stove = P[mask_stove]
        rgb_stove = rgb[mask_stove]
        
        # Find red mark: High R, Low G, Low B
        red_mask = (rgb_stove[:, 0] > 150) & (rgb_stove[:, 1] < 120) & (rgb_stove[:, 2] < 120)
        red_pts = P_stove[red_mask]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)[:2]
        
        # Find white pointer nose: High R, G, B
        white_mask = (rgb_stove[:, 0] > 180) & (rgb_stove[:, 1] > 180) & (rgb_stove[:, 2] > 180)
        white_pts = P_stove[white_mask]
        if len(white_pts) < 5:
            return s.fail('perception')
        
        # Find dark knob: Low R, G, B (excluding the burner)
        dark_mask = (rgb_stove[:, 0] < 100) & (rgb_stove[:, 1] < 100) & (rgb_stove[:, 2] < 100)
        dark_pts_all = P_stove[dark_mask]
        if len(dark_pts_all) < 5:
            return s.fail('perception')
            
        # Filter out the burner (dark disc)
        dist_to_burner = np.linalg.norm(dark_pts_all[:, :2] - burner_xy, axis=1)
        dark_pts_knob = dark_pts_all[dist_to_burner > 0.05]
        if len(dark_pts_knob) < 5:
            return s.fail('perception')
            
        # The knob center is the mean of the dark cluster nearest the mark
        dist_to_mark = np.linalg.norm(dark_pts_knob[:, :2] - mark_xy, axis=1)
        knob_pts = dark_pts_knob[dist_to_mark < 0.08]
        if len(knob_pts) < 5:
            return s.fail('perception')
        knob_xy = np.mean(knob_pts, axis=0)[:2]
        
        # The pointer nose is the white point closest to the knob cluster
        dist_white_knob = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
        white_near_knob = white_pts[dist_white_knob < 0.06]
        if len(white_near_knob) < 5:
            return s.fail('perception')
        # The pointer is the point furthest from the center of the knob
        dist_white_center = np.linalg.norm(white_near_knob[:, :2] - knob_xy, axis=1)
        pointer_xy = white_near_knob[np.argmax(dist_white_center)][:2]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # 2. Place Pot Phase
    with step(r, 'place_pot') as s:
        dest = place_at(burner_xy, z=burner_z)
        held, why = pick_for(r, pot, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 3. Turn Knob Phase
    with step(r, 'turn_knob') as s:
        C = knob_xy
        P_ptr = pointer_xy
        P_mark = mark_xy
        
        # Calculate angles relative to knob center
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        diff = wrap(theta_target - theta_curr)
        if abs(diff) < 0.05:
            # Knob already aligned
            return None

        # Grasp the knob's grip bar. The bar is aligned with the pointer.
        # Jaws must be square to the bar (perpendicular to pointer axis).
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        
        # Grasp point: 1.2 cm from center along the bar
        G = C + 0.012 * u_ptr
        
        # Height: base (6mm) + half-bar height (approx 7mm) = 13mm
        z_grasp = S_top + 0.013
        top_grasp = S_top + 0.025
        az_grasp = theta_curr + np.pi/2
        
        # Low-level grasp execution
        plan = plan_grasp(r, G, 0.015, top_grasp, z=z_grasp, az=az_grasp)
        
        # Approach and grab
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Execute the arc rotation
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

ACTION: TEST
