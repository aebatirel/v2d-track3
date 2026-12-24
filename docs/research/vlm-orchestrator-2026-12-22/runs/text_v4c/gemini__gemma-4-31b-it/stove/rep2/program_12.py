from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Place the pot on the burner and turn the stove's knob to the red mark.
    """
    
    # We need to identify the pot, burner, knob, and red mark.
    # The burner and knob are dark grey/black, the mark is red, the pointer is white.
    # Since we need color, we use r.look() and map RGB to P.
    
    with step(r, 'perception') as s:
        # Ensure arm is folded for look
        r.home()
        rgb, P_raw = r.look()
        sc = see(r)
        
        pot = sc.find('cup')
        stove = sc.find('tray') or sc.find('block')
        if pot is None or stove is None:
            return s.fail('perception')
        
        # P_raw is typically (H, W, 3) or (H*W, 3).
        H, W, _ = rgb.shape
        if P_raw.ndim == 2:
            P = P_raw.reshape(H, W, 3)
        else:
            P = P_raw
            
        S_top = stove.top
        
        # 1. Find the red mark (small red dot)
        # Red: high R, low G, low B
        red_mask = (rgb[:, :, 0] > 140) & (rgb[:, :, 1] < 120) & (rgb[:, :, 2] < 120)
        # Refine by height (on the stove top)
        red_mask &= (P[:, :, 2] > S_top - 0.005) & (P[:, :, 2] < S_top + 0.01)
        red_pts = P[red_mask]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)[:2]
        
        # 2. Find dark objects (burner and knob)
        # Dark: low R, G, B
        dark_mask = (rgb[:, :, 0] < 120) & (rgb[:, :, 1] < 120) & (rgb[:, :, 2] < 120)
        dark_mask &= (P[:, :, 2] > S_top - 0.005) & (P[:, :, 2] < S_top + 0.02)
        
        # Separate burner and knob using clustering (simplified: distance based on mark)
        # The mark is 10mm outside the knob base, so knob is very close to mark.
        dark_pts = P[dark_mask]
        if len(dark_pts) < 10:
            return s.fail('perception')
        
        # Calculate distances from mark to all dark points
        dists_to_mark = np.linalg.norm(dark_pts[:, :2] - mark_xy, axis=1)
        
        # The knob is the cluster near the mark.
        # Since the burner is a larger disc and typically further from the mark.
        # We use a threshold: the knob is definitely within 5cm of the mark.
        knob_pts = dark_pts[dists_to_mark < 0.05]
        burner_pts = dark_pts[dists_to_mark >= 0.05]
        
        if len(knob_pts) < 5 or len(burner_pts) < 5:
            # Fallback: Split by distance to mark
            # Knob is the nearest cluster, Burner is the farthest
            # This is risky, but better than failing.
            # Let's try finding two distinct clusters.
            return s.fail('perception')
        
        # Use outline_circle for the burner for better precision
        burner_rec = outline_circle(burner_pts[:, :2])
        burner_xy = burner_rec.center if burner_rec else np.mean(burner_pts, axis=0)[:2]
        knob_xy = np.mean(knob_pts, axis=0)[:2]
        
        # 3. Find the white pointer nose on the knob
        # White: high R, G, B
        white_mask = (rgb[:, :, 0] > 180) & (rgb[:, :, 1] > 180) & (rgb[:, :, 2] > 180)
        white_mask &= (P[:, :, 2] > S_top) & (P[:, :, 2] < S_top + 0.03)
        white_pts = P[white_mask]
        if len(white_pts) < 5:
            # Pointer might be too small or not perfectly white. Try slightly lower threshold.
            white_mask = (rgb[:, :, 0] > 150) & (rgb[:, :, 1] > 150) & (rgb[:, :, 2] > 150)
            white_mask &= (P[:, :, 2] > S_top) & (P[:, :, 2] < S_top + 0.03)
            white_pts = P[white_mask]
            
        if len(white_pts) < 5:
            return s.fail('perception')
        
        # The pointer is the white part furthest from the knob center
        dist_white_knob = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
        pointer_xy = white_pts[np.argmax(dist_white_knob)][:2]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # Phase 1: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Reference point is underside.
        dest = place_at(burner_xy, z=S_top + 0.003)
        
        held, why = pick_for(r, pot, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 2: Turn the knob
    with step(r, 'turn_knob') as s:
        C = knob_xy
        P_ptr = pointer_xy
        P_mark = mark_xy
        
        # Current pointer angle and target mark angle
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest path rotation
        diff = wrap(theta_target - theta_curr)
        if abs(diff) < 0.05:
            return None # Already aligned

        # Grasp the grip bar
        # The bar is along the vector C -> P_ptr.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Grasp slightly offset from center along the bar
        G = C + 0.012 * u_ptr
        
        # Height of the bar: Base 6mm + Bar ~12-15mm. Middle is ~13mm.
        z_grasp = S_top + 0.013
        top_grasp = S_top + 0.021
        # Jaws perpendicular to the bar axis
        az_grasp = theta_curr + np.pi/2
        
        # Plan and execute grasp
        plan = plan_grasp(r, G, 0.008, top_grasp, z=z_grasp, az=az_grasp)
        
        # Approach and grab
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Circular movement to turn the knob
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.012 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

