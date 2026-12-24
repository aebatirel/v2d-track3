from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Place the pot on the burner and turn the stove's knob to the red mark.
    """
    # Identify the pot, burner, knob, and red mark.
    # Burner and knob are dark grey/black, the mark is red, the pointer is white.
    # Based on the API, we assume r.look() returns filtered points and their colors:
    # rgb: (N, 3) and P: (N, 3), where N is the number of points passing the depth filter.

    with step(r, 'perception') as s:
        r.home()
        rgb, P = r.look()
        sc = see(r)
        
        # Pot is an open cylinder (cup)
        pot = sc.find('cup')
        # Stove is the flat base (tray or the largest block)
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        S_top = stove.top

        # Handle the case where rgb might be the full image (H, W, 3) or filtered (N, 3)
        if rgb.ndim == 3:
            # This case is unlikely given the task requirements and the API's look() returns,
            # but we'll try to process it by assuming P contains the valid indices.
            # However, the most probable simulation behavior is (N, 3) for both.
            # If rgb is (H, W, 3), we'd need a mapping to P (N, 3).
            # For now, we assume (N, 3) as per the hypothesis.
            # If this fails, the (N, 3) logic will trigger an IndexError.
            pass

        # 1. Find the red mark (small red dot)
        # Red: high R, low G, low B
        red_mask = (rgb[:, 0] > 130) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110)
        # Refine by height (must be on or near the stove top)
        red_mask &= (P[:, 2] > S_top - 0.005) & (P[:, 2] < S_top + 0.01)
        red_pts = P[red_mask]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)[:2]
        
        # 2. Find dark objects (burner and knob)
        # Dark: low R, G, B
        dark_mask = (rgb[:, 0] < 110) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110)
        dark_mask &= (P[:, 2] > S_top - 0.005) & (P[:, 2] < S_top + 0.02)
        dark_pts = P[dark_mask]
        if len(dark_pts) < 10:
            return s.fail('perception')
        
        # The knob is the dark cluster near the mark.
        # Distances from mark to all dark points
        dists_to_mark = np.linalg.norm(dark_pts[:, :2] - mark_xy, axis=1)
        knob_pts = dark_pts[dists_to_mark < 0.06]
        burner_pts = dark_pts[dists_to_mark >= 0.06]
        
        if len(knob_pts) < 5 or len(burner_pts) < 5:
            return s.fail('perception')
        
        # Use outline_circle for burner center
        burner_rec = outline_circle(burner_pts[:, :2])
        burner_xy = burner_rec.center if burner_rec else np.mean(burner_pts, axis=0)[:2]
        knob_xy = np.mean(knob_pts, axis=0)[:2]
        
        # 3. Find the white pointer nose on the knob
        # White: high R, G, B
        white_mask = (rgb[:, 0] > 160) & (rgb[:, 1] > 160) & (rgb[:, 2] > 160)
        white_mask &= (P[:, 2] > S_top) & (P[:, 2] < S_top + 0.03)
        white_pts = P[white_mask]
        if len(white_pts) < 5:
            return s.fail('perception')
        
        # The pointer is the white part furthest from the knob center (on the knob)
        dist_white_knob = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
        # Ensure we only look at white points near the knob
        white_near_knob = white_pts[dist_white_knob < 0.04]
        if len(white_near_knob) < 5:
            return s.fail('perception')
        dist_white_knob_final = np.linalg.norm(white_near_knob[:, :2] - knob_xy, axis=1)
        pointer_xy = white_near_knob[np.argmax(dist_white_knob_final)][:2]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # Phase 1: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Reference point (underside) goes to burner top.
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
        
        # Current pointer angle and target mark angle relative to knob center
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest path rotation
        diff = wrap(theta_target - theta_curr)
        if abs(diff) < 0.05:
            # Already aligned, but we must ensure the pot is on burner (done)
            return None

        # Grasp the grip bar of the knob.
        # The bar is along the axis from center to pointer.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Offset from center to the middle of the grip bar (approx 1.5 cm)
        G = C + 0.015 * u_ptr
        
        # Height: base (6mm) + half-bar (approx 7mm) = 13mm above stove.
        z_grasp = S_top + 0.013
        # Top of gripper pads (clearance)
        top_grasp = S_top + 0.025
        # Jaws should be square to the bar (perpendicular to pointer axis)
        az_grasp = theta_curr + np.pi/2
        
        # Use generic primitives for knob turn
        plan = plan_grasp(r, G, 0.008, top_grasp, z=z_grasp, az=az_grasp)
        
        # Approach, grab, and lift slightly
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Circular movement to turn the knob
        # r.follow takes p_fn(u) and R_fn(u) for u in [0, 1]
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.015 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and return
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

