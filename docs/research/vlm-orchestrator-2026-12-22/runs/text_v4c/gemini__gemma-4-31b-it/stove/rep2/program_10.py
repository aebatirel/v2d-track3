from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Plan:
    1. Perception:
       - Identify the stove (tray/block) and the pot (cup).
       - Use the point cloud to find the red mark (target) and the white pointer.
       - Separate the burner (large dark disc) from the knob (small dark object near the pointer).
       - Calculate current and target angles for the knob.
    2. Placement:
       - Place the pot on the burner (3mm above the stove top).
    3. Manipulation:
       - Grasp the knob's grip bar.
       - Rotate the knob until the pointer aligns with the red mark.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Basic parts
        pot = sc.find('cup')
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # 2. Color-based perception using point cloud
        P = np.array(sc.P)
        if P.ndim < 2 or P.shape[1] < 6:
            return s.fail('perception')
        
        # Coordinates and Colors: [x, y, z, r, g, b]
        # Color masks (values 0-255)
        white_mask = (P[:, 3] > 180) & (P[:, 4] > 180) & (P[:, 5] > 180)
        red_mask = (P[:, 3] > 150) & (P[:, 4] < 110) & (P[:, 5] < 110)
        dark_mask = (P[:, 3] < 120) & (P[:, 4] < 120) & (P[:, 5] < 120)
        
        # Points on the stove top (within a small range of stove.top)
        stove_z_mask = (P[:, 2] > stove.top - 0.005) & (P[:, 2] < stove.top + 0.03)
        
        # Find the red mark (target)
        red_pts = P[red_mask & stove_z_mask][:, :2]
        if len(red_pts) < 3:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)
        
        # Find the white pointer
        white_pts = P[white_mask & stove_z_mask][:, :2]
        if len(white_pts) < 3:
            return s.fail('perception')
        
        # Separate the burner from the knob
        # Both are dark, but the knob is near the white pointer.
        dark_pts = P[dark_mask & stove_z_mask][:, :2]
        if len(dark_pts) < 10:
            return s.fail('perception')
        
        # First white point as a proxy for the knob area
        white_ref = white_pts[0]
        dist_to_white = np.linalg.norm(dark_pts - white_ref, axis=1)
        
        # Points close to the white pointer are part of the knob
        knob_pts = dark_pts[dist_to_white < 0.06]
        # Points far from the white pointer are part of the burner
        burner_pts = dark_pts[dist_to_white >= 0.06]
        
        if len(knob_pts) < 5 or len(burner_pts) < 5:
            return s.fail('perception')
        
        # Use centroids for locations
        knob_xy = np.mean(knob_pts, axis=0)
        # For the burner, since it's a disc, let's refine the center
        burner_rec = outline_circle(burner_pts)
        burner_xy = burner_rec.center if burner_rec else np.mean(burner_pts, axis=0)
        
        # The pointer nose is the white point furthest from the knob center
        dist_white_knob = np.linalg.norm(white_pts - knob_xy, axis=1)
        pointer_xy = white_pts[np.argmax(dist_white_knob)]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall on the stove top. 
        # Place at the burner's center, Z = stove top + 3mm.
        dest = place_at(burner_xy, z=stove.top + 0.003)
        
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
        
        # Shortest path rotation
        diff = wrap(theta_target - theta_curr)
        
        if abs(diff) < 0.05:
            s.note(status='already_aligned')
            return None

        # Grasp the grip bar:
        # The bar is aligned with the pointer axis (C -> P_ptr).
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        
        # Grasp at a point G on the bar, approx 1.5cm from center
        G = C + 0.015 * u_ptr
        
        # Z height: Stove top + base (6mm) + offset for the bar center (~7mm)
        z_grasp = stove.top + 0.013
        # Gripper azimuth: perpendicular to the pointer axis to pinch the bar
        az_grasp = theta_curr + np.pi/2
        
        # Use low-level primitives to grab the knob
        # Bar width is approx 7mm.
        plan = plan_grasp(r, G, 0.007, 0.021, z=z_grasp, az=az_grasp)
        
        # Approach and grab
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Circular path for rotation
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            # Maintain distance 1.5cm from center
            return np.append(C + 0.015 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            # Gripper remains perpendicular to the radial axis
            return topdown_R(angle + np.pi/2)
        
        # Perform the turn
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and fold away
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

ACTION: TEST
