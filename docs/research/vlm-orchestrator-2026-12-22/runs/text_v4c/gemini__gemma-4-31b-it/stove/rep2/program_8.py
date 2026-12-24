from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Plan:
    1. Perception:
       - Find the pot (cup), stove (tray/block), and burner (disc).
       - Use the point cloud (sc.P) to find the red mark and white pointer.
       - Identify the knob by its position relative to the pointer and burner.
    2. Placing the pot:
       - Place the pot centered on the burner.
    3. Turning the knob:
       - Calculate the current pointer angle and the target mark angle.
       - Grasp the knob's grip bar tangentially.
       - Rotate the knob using r.follow to the target angle.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find basic parts
        pot = sc.find('cup')
        stove = sc.find('tray') or sc.find('block')
        burner = sc.find('disc')
        
        if pot is None or stove is None or burner is None:
            return s.fail('perception')
        
        P_all = np.array(sc.P)
        # In this environment, sc.P often contains [x, y, z, r, g, b]
        if P_all.shape[1] < 6:
            # If colors are not in P, this task's requirements (red mark, white pointer) 
            # cannot be met without a projection matrix from the image.
            return s.fail('perception')
        
        # 1. Color masks on the point cloud
        # Red: High Red, significantly higher than Green and Blue
        red_mask = (P_all[:, 3] > 150) & (P_all[:, 3] > P_all[:, 4] + 50) & (P_all[:, 3] > P_all[:, 5] + 50)
        # White: All channels high
        white_mask = (P_all[:, 3] > 180) & (P_all[:, 4] > 180) & (P_all[:, 5] > 180)
        # Dark: All channels low (for knob/burner)
        dark_mask = (P_all[:, 3] < 100) & (P_all[:, 4] < 100) & (P_all[:, 5] < 100)
        
        # 2. Find the red mark
        red_pts = P_all[red_mask][:, :2]
        if len(red_pts) < 5:
            return s.fail('perception')
        # The mark is on the stove top
        dist_to_stove = np.linalg.norm(red_pts - np.array(stove.center), axis=1)
        if len(red_pts) > 0:
            mark_xy = red_pts[np.argmin(dist_to_stove)]
        else:
            return s.fail('perception')
        
        # 3. Find the white pointer and the knob
        white_pts = P_all[white_mask][:, :2]
        if len(white_pts) < 5:
            return s.fail('perception')
            
        # The knob is a dark cluster associated with white points
        dark_pts = P_all[dark_mask][:, :2]
        if len(dark_pts) < 10:
            return s.fail('perception')
            
        # The knob's center is the average of dark points near the white points
        dist_dark_to_white = np.linalg.norm(dark_pts[:, None, :] - white_pts[0], axis=2)
        knob_candidates = dark_pts[np.min(dist_dark_to_white, axis=1) < 0.06]
        if len(knob_candidates) < 10:
            return s.fail('perception')
        knob_xy = np.mean(knob_candidates, axis=0)
        
        # The pointer nose is the white point furthest from the knob center
        dist_white_knob = np.linalg.norm(white_pts - knob_xy, axis=1)
        pointer_xy = white_pts[np.argmax(dist_white_knob)]
        
        burner_xy = np.array(burner.center)
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner is ~3mm above stove top. Pot reference is its underside.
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
        
        # Current and target angles (rad) relative to knob center C
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest angular distance
        diff = wrap(theta_target - theta_curr)
        
        if abs(diff) < 0.05:
            s.note(status='already_aligned')
            return None

        # The grip bar is aligned with the pointer axis.
        # Grab a point on the bar, approx 1.5cm from the center.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        G = C + 0.015 * u_ptr
        
        # Height: Stove top + knob base (6mm) + half bar height (~7mm)
        z_grasp = stove.top + 0.013
        # Gripper azimuth perpendicular to the pointer axis to pinch the bar
        az_grasp = theta_curr + np.pi/2
        
        # Plan a simple grasp for the bar (width ~7mm, length ~21mm)
        plan = plan_grasp(r, G, 0.007, 0.021, z=z_grasp, az=az_grasp)
        
        # Approach and grab
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Circular path for rotation to target angle
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.015 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            # Keep gripper perpendicular to the bar during rotation
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and fold away
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

ACTION: TEST
