from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Plan:
    1. Perception:
       - Find the pot (cup).
       - Find the burner (largest disc).
       - Find the knob (smallest disc).
       - Find the red mark (red points).
       - Find the pointer nose (white point furthest from knob center).
    2. Placing the pot:
       - Pick the pot and place it centered on the burner (z=0.003).
    3. Turning the knob:
       - Calculate current pointer angle and target mark angle.
       - Plan a tangential grasp on the grip bar.
       - Rotate the knob using a circular path (r.follow).
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Find the burner and knob base using 'disc' detection
        discs = sc.all('disc')
        if len(discs) < 2:
            return s.fail('perception')
        
        # Burner: 3.0-3.5 cm radius. Knob base: 1.4-1.7 cm radius.
        burner = max(discs, key=lambda d: d.disc.radius)
        knob_base = min(discs, key=lambda d: d.disc.radius)
        
        burner_xy = burner.center
        knob_xy = knob_base.center
        
        # 3. Find the red mark (red dot)
        P_all = np.array(sc.P)
        rgb_all = np.array(sc.rgb)
        red_mask = (rgb_all[:, 0] > 140) & (rgb_all[:, 1] < 120) & (rgb_all[:, 2] < 120)
        red_pts = P_all[red_mask][:, :2]
        if len(red_pts) < 3:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)
        
        # 4. Find the white pointer nose
        white_mask = (rgb_all[:, 0] > 200) & (rgb_all[:, 1] > 200) & (rgb_all[:, 2] > 200)
        white_pts = P_all[white_mask][:, :2]
        if len(white_pts) < 3:
            return s.fail('perception')
        
        # Filter white points near the knob
        dist_to_knob = np.linalg.norm(white_pts - knob_xy, axis=1)
        near_knob_mask = dist_to_knob < 0.04
        white_near = white_pts[near_knob_mask]
        if len(white_near) < 3:
            return s.fail('perception')
        
        # The pointer nose is the white point furthest from the knob center
        dist_near = np.linalg.norm(white_near - knob_xy, axis=1)
        pointer_xy = white_near[np.argmax(dist_near)]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner top is 3mm.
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
        
        # Shortest angular distance
        diff = wrap(theta_target - theta_curr)
        
        if abs(diff) < 0.05:
            s.note(status='already_aligned')
            return None

        # Grasp the bar tangentially.
        # Grip bar is aligned with the pointer.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Grasp point G: slightly offset from center along the bar axis
        G = C + 0.015 * u_ptr
        
        # Height: Base (6mm) + half bar height (approx 7.5mm) = 13.5mm
        z_grasp = 0.0135
        # Gripper azimuth perpendicular to the bar to pinch it
        az_grasp = theta_curr + np.pi/2
        
        # Plan grasp for the bar (approx 7mm width, 21mm top)
        plan = plan_grasp(r, G, 0.007, 0.021, z=z_grasp, az=az_grasp)
        
        # Approach and grab
        # Move to a hover position above the grasp point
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
            # Maintain tangential orientation
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and return
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

