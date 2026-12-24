from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Place pot on the burner and turn the stove knob to the red mark.
    
    Plan:
    1. Use see(r) to find the pot and the stove.
    2. Process the point cloud to identify the red mark, the burner, and the knob.
    3. Place the pot on the burner.
    4. Grasp the knob's grip bar and rotate it until the white pointer aligns with the red mark.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify major parts
        pot = sc.find('cup')
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # 2. Process point cloud for stove features
        P = np.array(sc.P)
        if P.ndim < 2 or P.shape[1] < 6:
            return s.fail('perception')
        
        # Colors: [x, y, z, r, g, b]
        # Red mask (mark)
        red_mask = (P[:, 3] > 150) & (P[:, 4] < 120) & (P[:, 5] < 120)
        # White mask (pointer)
        white_mask = (P[:, 3] > 180) & (P[:, 4] > 180) & (P[:, 5] > 180)
        # Dark mask (burner and knob)
        dark_mask = (P[:, 3] < 110) & (P[:, 4] < 110) & (P[:, 5] < 110)
        
        # Only consider points on the stove top surface
        stove_z_mask = (P[:, 2] > stove.top - 0.005) & (P[:, 2] < stove.top + 0.03)
        
        # Find the red mark
        red_pts = P[red_mask & stove_z_mask][:, :2]
        if len(red_pts) < 3:
            return s.fail('perception')
        mark_xy = np.mean(red_pts, axis=0)
        
        # Separate dark points into Burner and Knob
        # The knob is near the red mark; the burner is typically further away.
        dark_pts = P[dark_mask & stove_z_mask][:, :2]
        if len(dark_pts) < 10:
            return s.fail('perception')
        
        dist_to_mark = np.linalg.norm(dark_pts - mark_xy, axis=1)
        knob_pts = dark_pts[dist_to_mark < 0.10] # Knob is within 10cm of mark
        burner_pts = dark_pts[dist_to_mark >= 0.10]
        
        if len(knob_pts) < 5 or len(burner_pts) < 5:
            # Fallback: Separate by cluster size
            # (Actually, let's just try to find the larger one as the burner)
            # We'll use a simple spatial split if the mark distance fails.
            # But in this task, the mark is always near the knob.
            return s.fail('perception')
            
        # Burner center
        burner_rec = outline_circle(burner_pts)
        burner_xy = burner_rec.center if burner_rec else np.mean(burner_pts, axis=0)
        
        # Knob center
        knob_xy = np.mean(knob_pts, axis=0)
        
        # Pointer: White point furthest from knob center
        white_pts = P[white_mask & stove_z_mask][:, :2]
        if len(white_pts) < 3:
            return s.fail('perception')
        
        dist_white_knob = np.linalg.norm(white_pts - knob_xy, axis=1)
        pointer_xy = white_pts[np.argmax(dist_white_knob)]
        
        s.note(burner_xy=burner_xy, knob_xy=knob_xy, mark_xy=mark_xy, pointer_xy=pointer_xy)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Place at its center.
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
        
        # Angles relative to knob axis
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Calculate rotation (shortest path)
        diff = wrap(theta_target - theta_curr)
        
        if abs(diff) < 0.05: # Already aligned
            return None

        # Setup Grasp on the grip bar
        # Grip bar is along the vector C -> P_ptr.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        
        # Grasp point G: offset from center along the bar
        G = C + 0.015 * u_ptr
        
        # Heights:
        # Base = 6mm. Bar height = 12-15mm. Total = 21mm.
        z_grasp = stove.top + 0.013  # Middle of the bar
        top_grasp = stove.top + 0.021 # Top of the bar
        
        # Gripper azimuth: perpendicular to the bar axis
        az_grasp = theta_curr + np.pi/2
        
        # Plan and execute grasp
        # Width ~ 7mm for the bar.
        plan = plan_grasp(r, G, 0.007, top_grasp, z=z_grasp, az=az_grasp)
        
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
            # Keep gripper perpendicular to the radial axis
            return topdown_R(angle + np.pi/2)
        
        # Rotate the knob
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and finish
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(az_grasp), T=0.5)
        r.home()

    return None

