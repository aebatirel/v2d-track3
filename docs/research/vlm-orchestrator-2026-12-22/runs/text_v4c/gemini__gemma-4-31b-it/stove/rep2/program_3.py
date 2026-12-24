from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Plan:
    1. Use color analysis on sc.P and sc.rgb to find the burner, knob, red mark, and white pointer.
    2. Use place_at to position the pot on the burner.
    3. Plan a tangential grasp on the knob's grip bar.
    4. Rotate the knob to align the pointer with the red mark using r.follow.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Find burner and knob using dark points
        # Burner and knob are black/dark grey; stove is white/grey/beige
        dark_pts = []
        for p, c in zip(sc.P, sc.rgb):
            if max(c) < 100: # Dark points (Black/Dark Grey)
                dark_pts.append(p[:2])
        
        if len(dark_pts) < 20:
            return s.fail('perception')
        
        # Cluster dark points into two groups: Burner (large) and Knob (small)
        # Use a simple furthest-point heuristic for initial centroids
        pts = np.array(dark_pts)
        c0 = pts[0]
        dists = np.linalg.norm(pts - c0, axis=1)
        c1 = pts[np.argmax(dists)]
        
        cluster0 = []
        cluster1 = []
        for p in pts:
            if np.linalg.norm(p - c0) < np.linalg.norm(p - c1):
                cluster0.append(p)
            else:
                cluster1.append(p)
        
        # The burner is the larger cluster, the knob is the smaller one.
        # Also, the knob is closer to the robot (smaller x).
        if len(cluster0) > len(cluster1):
            burner_pts, knob_pts = cluster0, cluster1
        else:
            burner_pts, knob_pts = cluster1, cluster0
            
        burner_xy = np.mean(burner_pts, axis=0)
        knob_xy = np.mean(knob_pts, axis=0)
        
        # 3. Find the red mark
        red_pts = []
        for p, c in zip(sc.P, sc.rgb):
            if c[0] > 150 and c[1] < 110 and c[2] < 110:
                red_pts.append(p[:2])
        if not red_pts:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)
        
        # 4. Find the white pointer nose
        white_pts = []
        for p, c in zip(sc.P, sc.rgb):
            if c[0] > 180 and c[1] > 180 and c[2] > 180:
                if np.linalg.norm(p[:2] - knob_xy) < 0.06:
                    white_pts.append(p[:2])
        if not white_pts:
            return s.fail('perception')
        # Pointer is the white point furthest from the knob center
        pointer_xy = max(white_pts, key=lambda p: np.linalg.norm(p - knob_xy))
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner top is 3mm above table
        dest = place_at(burner_xy, z=0.003, gap=0.001)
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
        
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest angular distance
        diff = (theta_target - theta_curr + np.pi) % (2 * np.pi) - np.pi
        
        if abs(diff) < 0.05:
            s.note(status='already_aligned')
            return None

        # Grip the bar tangentially
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Grasp point 2cm from center
        G = C + 0.02 * u_ptr
        z_grasp = 0.012 # Above the 6mm base, centered on the 15mm bar
        az_grasp = theta_curr + np.pi/2
        
        # plan_grasp for a small cylinder-like grip (the bar)
        # Bar thickness is 6-8mm
        plan = plan_grasp(r, G, 0.007, z_grasp, az=az_grasp)
        
        # Move to grasp
        r.move_line(np.append(G, z_grasp + 0.02), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Define the arc for rotation
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.02 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and finish
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

ACTION: TEST
