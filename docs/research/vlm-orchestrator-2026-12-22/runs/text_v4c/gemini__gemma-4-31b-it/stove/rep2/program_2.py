from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    1. Identify the pot (cup), burner (large disc), and knob (small disc or block).
    2. Identify the red mark and the white pointer nose using color analysis.
    3. Place the pot on the burner.
    4. Grasp the knob's grip bar and rotate it to the mark.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Find the burner (the largest disc)
        discs = sc.all('disc')
        if not discs:
            return s.fail('perception')
        burner = max(discs, key=lambda x: x.radius)
        
        # 3. Find the knob
        # The knob is likely the other disc (smaller) or a 'block'
        knob = None
        if len(discs) > 1:
            knob = min(discs, key=lambda x: x.radius)
        else:
            knob = sc.find('block')
            
        if knob is None:
            return s.fail('perception')
        
        knob_center = np.array(knob.center)
        
        # 4. Identify the red mark (red points)
        red_pts = []
        for p, color in zip(sc.P, sc.rgb):
            # Red detection: R is high, G and B are low
            if color[0] > 150 and color[1] < 110 and color[2] < 110:
                red_pts.append(p[:2])
        if not red_pts:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)
        
        # 5. Identify the pointer (white points near the knob)
        white_pts = []
        for p, color in zip(sc.P, sc.rgb):
            # White detection: all channels high
            if color[0] > 170 and color[1] > 170 and color[2] > 170:
                # Only look near the knob
                if np.linalg.norm(p[:2] - knob_center) < 0.05:
                    white_pts.append(p[:2])
        if not white_pts:
            return s.fail('perception')
        # The pointer is the white point furthest from the knob center
        pointer_xy = max(white_pts, key=lambda p: np.linalg.norm(p - knob_center))
        
        s.note(mark_xy=mark_xy, pointer_xy=pointer_xy, knob_center=knob_center)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner is a disc, so place_on centers on it.
        dest = place_on(burner, pot, gap=0.001)
        held, why = pick_for(r, pot, dest)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 2: Turn the knob ---
    with step(r, 'turn_knob') as s:
        C = knob_center
        P_ptr = pointer_xy
        P_mark = mark_xy
        
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Calculate the shortest angular distance to turn
        diff = theta_target - theta_curr
        diff = (diff + np.pi) % (2 * np.pi) - np.pi
        
        if abs(diff) < 0.05: # Already aligned (~3 deg)
            s.note(status='already_aligned')
            return None

        # Grasp target on the grip bar.
        # Bar is radial. To grip the bar, we grasp at a point along the current pointer direction.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Grip slightly inside the pointer nose, approx 1.5cm from center.
        G = C + 0.015 * u_ptr
        
        # Grip bar thickness is 6-8mm. Use 7mm for plan_grasp.
        # Grasp height is just above the base.
        z_grasp = knob.top + 0.005
        
        # Azimuth for the gripper: must be tangential to the radial bar.
        az_grasp = theta_curr + np.pi/2
        
        # Plan the grasp
        plan = plan_grasp(r, G, 0.007, z_grasp, az=az_grasp)
        
        # Execute grasp
        # First approach and grab
        r.move_line(np.append(G, z_grasp + 0.02), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Rotate the knob along a circular arc using r.follow
        # p_fn(u) provides the TCP position; R_fn(u) provides the rotation.
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.015 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            return topdown_R(angle + np.pi/2)
        
        # Perform the rotation (T = 3.0s is usually enough for these arcs)
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and home
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

