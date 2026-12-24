from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Plan:
    1. Perception:
       - Find the pot (cup), burner (disc), and stove (tray/block).
       - Use the point cloud (sc.P) to identify the red mark (target) and 
         the white pointer (current state of the knob).
       - Compute the knob's center and the required rotation.
    2. Placement:
       - Move the pot from the table onto the burner.
    3. Manipulation:
       - Grasp the knob's grip bar.
       - Rotate the knob until the pointer aligns with the red mark.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Basic parts
        pot = sc.find('cup')
        burner = sc.find('disc')
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or burner is None or stove is None:
            return s.fail('perception')
        
        # Use point cloud for colors
        P = np.array(sc.P)
        if P.ndim < 2 or P.shape[1] < 6:
            return s.fail('perception')
        
        # Mask colors: [x, y, z, r, g, b]
        # Red mark: R is high, G and B are low
        red_mask = (P[:, 3] > 140) & (P[:, 3] > P[:, 4] + 40) & (P[:, 3] > P[:, 5] + 40)
        # White pointer: R, G, B all high
        white_mask = (P[:, 3] > 170) & (P[:, 4] > 170) & (P[:, 5] > 170)
        # Dark knob/burner: R, G, B all low
        dark_mask = (P[:, 3] < 100) & (P[:, 4] < 100) & (P[:, 5] < 100)
        
        # 1. Find Red Mark
        red_pts = P[red_mask][:, :2]
        if len(red_pts) < 5:
            return s.fail('perception')
        # The mark is on the stove top; pick the point closest to the stove center
        mark_xy = red_pts[np.argmin(np.linalg.norm(red_pts - np.array(stove.center), axis=1))]
        
        # 2. Find White Pointer
        white_pts = P[white_mask][:, :2]
        if len(white_pts) < 5:
            return s.fail('perception')
        
        # 3. Find Knob Center
        # The knob is a dark cluster near the white pointer
        dark_pts = P[dark_mask][:, :2]
        if len(dark_pts) < 10:
            return s.fail('perception')
        
        # Filter dark points to those near the white points to avoid the burner
        # (Burner is a disc, we can also exclude points near burner.center)
        dist_to_white = np.linalg.norm(dark_pts[:, None, :] - white_pts[0], axis=2)
        knob_pts = dark_pts[np.min(dist_to_white, axis=1) < 0.05]
        if len(knob_pts) < 10:
            return s.fail('perception')
        knob_xy = np.mean(knob_pts, axis=0)
        
        # The pointer nose is the white point furthest from the knob center
        dist_white_knob = np.linalg.norm(white_pts - knob_xy, axis=1)
        pointer_xy = white_pts[np.argmax(dist_white_knob)]
        
        s.note(burner_xy=burner.center, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # place_on puts the reference point (pot underside) on base.top
        dest = place_on(burner, pot)
        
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
        
        # Current and target angles
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest path
        diff = wrap(theta_target - theta_curr)
        
        if abs(diff) < 0.05:
            s.note(status='already_aligned')
            return None

        # Grasp logic:
        # The grip bar is aligned with the pointer axis (C -> P_ptr).
        # We grasp the bar at a point G, approx 1.5cm from the center.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        G = C + 0.015 * u_ptr
        
        # Height: Stove top + knob base (6mm) + half bar height (~7mm)
        z_grasp = stove.top + 0.013
        # Gripper azimuth perpendicular to the pointer axis to pinch the bar
        az_grasp = theta_curr + np.pi/2
        
        # Use lower-level primitive to grab the small knob part
        plan = plan_grasp(r, G, 0.007, 0.021, z=z_grasp, az=az_grasp)
        
        # Approach and grab
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Circular path for rotation
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.015 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            # Maintain perpendicularity to the bar
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and clear
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

