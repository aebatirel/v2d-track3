from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Place the pot on the burner of a toy stove and turn the stove's knob 
    until its pointer points at the red mark.
    """
    # 1. Perception Phase
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        
        # Identify the Pot (cup)
        pot = sc.find('cup')
        # Identify the Stove (usually a tray or a large block)
        stove = sc.find('tray') or sc.find('block')
        # Identify the Burner (disc)
        burner = sc.find('disc')
        
        if pot is None or stove is None or burner is None:
            # Fallback: if burner is not found as a disc, we might need to 
            # find the dark disc on the stove manually.
            return s.fail('perception')
        
        # The stove top height
        S_top = stove.top
        burner_xy = burner.center
        burner_z = burner.top # Usually S_top + 0.003

        # Find the red mark and the knob using colors
        # We assume sc.rgb and sc.P are aligned (N, 3) arrays.
        P = sc.P
        rgb = sc.rgb
        
        if rgb.ndim == 3 and rgb.shape[0] != P.shape[0]:
            # If rgb is an image (H, W, 3), this program fails as we lack projection.
            # However, in lib4 Scene, sc.rgb is typically the (N, 3) array.
            return s.fail('perception')

        # Red Mark: High R, Low G, Low B
        red_mask = (rgb[:, 0] > 150) & (rgb[:, 1] < 120) & (rgb[:, 2] < 120)
        # Filter by height to ensure it's on the stove
        red_mask &= (P[:, 2] > S_top - 0.005) & (P[:, 2] < S_top + 0.01)
        red_pts = P[red_mask]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)[:2]
        
        # White Pointer: High R, High G, High B
        white_mask = (rgb[:, 0] > 180) & (rgb[:, 1] > 180) & (rgb[:, 2] > 180)
        white_mask &= (P[:, 2] > S_top) & (P[:, 2] < S_top + 0.03)
        white_pts = P[white_mask]
        if len(white_pts) < 5:
            return s.fail('perception')

        # The knob is the dark cluster on the stove, opposite to the burner
        # Let's find the knob center by looking for a dark block or clustering
        dark_mask = (rgb[:, 0] < 100) & (rgb[:, 1] < 100) & (rgb[:, 2] < 100)
        dark_mask &= (P[:, 2] > S_top - 0.005) & (P[:, 2] < S_top + 0.03)
        dark_pts = P[dark_mask][:, :2]
        
        # Filter out the burner points from the dark points to find the knob
        dist_to_burner = np.linalg.norm(dark_pts - burner_xy, axis=1)
        knob_candidates = dark_pts[dist_to_burner > 0.05]
        if len(knob_candidates) < 10:
            return s.fail('perception')
        
        # The knob is the cluster nearest to the mark
        dist_to_mark = np.linalg.norm(knob_candidates - mark_xy, axis=1)
        knob_pts = knob_candidates[dist_to_mark < 0.08]
        if len(knob_pts) < 5:
            return s.fail('perception')
        knob_xy = np.mean(knob_pts, axis=0)
        
        # Now find the white pointer nose closest to the knob center
        dist_white_knob = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
        white_near_knob = white_pts[dist_white_knob < 0.05]
        if len(white_near_knob) < 5:
            return s.fail('perception')
        # The pointer nose is the white point furthest from the knob center
        dist_white_knob_final = np.linalg.norm(white_near_knob[:, :2] - knob_xy, axis=1)
        pointer_xy = white_near_knob[np.argmax(dist_white_knob_final)][:2]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # 2. Place Pot Phase
    with step(r, 'place_pot') as s:
        # Burner top is the target height for the pot underside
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
        
        # Current pointer angle and target mark angle relative to knob center
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest path rotation
        diff = wrap(theta_target - theta_curr)
        if abs(diff) < 0.05:
            return None

        # Grasp the knob's grip bar. 
        # The bar is along the axis from center to pointer.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        
        # Grasp point: offset from center along the bar (approx 1cm)
        G = C + 0.01 * u_ptr
        
        # Height: base (6mm) + half-bar height (~7mm) = 13mm above stove
        z_grasp = S_top + 0.013
        # Top of gripper pads
        top_grasp = S_top + 0.025
        # Jaws should be square to the bar (perpendicular to pointer axis)
        az_grasp = theta_curr + np.pi/2
        
        # Plan the grasp for the knob
        # Using plan_grasp and grab from low-level API
        plan = plan_grasp(r, G, 0.01, top_grasp, z=z_grasp, az=az_grasp)
        
        # Approach, grab, and hold
        r.move_line(np.append(G, z_grasp + 0.03), topdown_R(az_grasp), T=1.0)
        grab(r, plan)
        r.hold(0.2)
        
        # Circular movement to turn the knob
        # Use r.follow to execute the arc
        def p_fn(u):
            angle = theta_curr + u * diff
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            return np.append(C + 0.01 * u_rot, z_grasp)
        
        def R_fn(u):
            angle = theta_curr + u * diff
            return topdown_R(angle + np.pi/2)
        
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and return
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

ACTION: TEST
