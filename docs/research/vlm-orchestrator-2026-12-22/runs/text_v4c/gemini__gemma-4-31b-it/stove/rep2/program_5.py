from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Plan:
    1. Perception: Identify the pot (cup), the burner (large disc), 
       the knob (small dark object), the red mark (red dot), and the white pointer.
    2. Placement: Place the pot centered on the burner.
    3. Turning: Grasp the knob's grip bar and rotate it until the pointer aligns with the mark.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Find burner: The burner is a black disc, 3.0-3.5 cm in radius.
        # In the scene, it's likely the largest identified disc.
        discs = sc.all('disc')
        if discs:
            # The burner is significantly larger (r=3-3.5cm) than the knob base (r=1.4-1.7cm)
            burner_part = max(discs, key=lambda d: d.disc.radius)
            burner_xy = burner_part.center
        else:
            # Fallback to color if disc not found
            dark_pts = np.array([p[:2] for p, c in zip(sc.P, sc.rgb) if np.max(c) < 100])
            if len(dark_pts) < 20:
                return s.fail('perception')
            # Simple K-means to separate burner (large) and knob (small)
            c0, c1 = dark_pts[0], dark_pts[-1]
            for _ in range(5):
                d0 = np.linalg.norm(dark_pts - c0, axis=1)
                d1 = np.linalg.norm(dark_pts - c1, axis=1)
                cluster0 = dark_pts[d0 < d1]
                cluster1 = dark_pts[d0 >= d1]
                if len(cluster0) > 0: c0 = np.mean(cluster0, axis=0)
                if len(cluster1) > 0: c1 = np.mean(cluster1, axis=0)
            burner_xy = c0 if len(cluster0) > len(cluster1) else c1
            knob_xy = c1 if len(cluster0) > len(cluster1) else c0

        # 3. Find the knob center (if not already found)
        if 'knob_xy' not in locals():
            dark_pts = np.array([p[:2] for p, c in zip(sc.P, sc.rgb) if np.max(c) < 100])
            # Find the cluster furthest from the burner
            dists_to_burner = np.linalg.norm(dark_pts - burner_xy, axis=1)
            knob_cluster = dark_pts[dists_to_burner > 0.05]
            if len(knob_cluster) < 5:
                return s.fail('perception')
            knob_xy = np.mean(knob_cluster, axis=0)
        
        # 4. Find the red mark (red dot)
        red_pts = np.array([p[:2] for p, c in zip(sc.P, sc.rgb) if c[0] > 140 and c[1] < 110 and c[2] < 110])
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)
        
        # 5. Find the white pointer nose (white point furthest from knob center)
        white_pts = np.array([p[:2] for p, c in zip(sc.P, sc.rgb) if np.min(c) > 180])
        if len(white_pts) < 5:
            return s.fail('perception')
        # Filter white points to those near the knob
        near_knob = white_pts[np.linalg.norm(white_pts - knob_xy, axis=1) < 0.05]
        if len(near_knob) < 5:
            return s.fail('perception')
        pointer_xy = near_knob[np.argmax(np.linalg.norm(near_knob - knob_xy, axis=1))]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall.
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
        
        # Current and target angles (rad)
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest angular distance (wrap to -pi, pi)
        diff = (theta_target - theta_curr + np.pi) % (2 * np.pi) - np.pi
        
        if abs(diff) < 0.1:
            s.note(status='already_aligned')
            return None

        # Grasp the bar tangentially.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Grasp point on the bar axis
        G = C + 0.02 * u_ptr
        # Height: Base (6mm) + half of bar height (approx 7.5mm) = 13.5mm
        z_grasp = 0.0135 
        # Gripper azimuth perpendicular to the bar to pinch it
        az_grasp = theta_curr + np.pi/2
        
        # Plan grasp for the bar (width 6-8mm, height 12-15mm)
        plan = plan_grasp(r, G, 0.008, 0.015, z=z_grasp, az=az_grasp)
        
        # Approach and grab
        r.move_line(np.append(G, z_grasp + 0.02), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Define the circular path for rotation
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.02 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            # Maintain tangential orientation
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and return
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

