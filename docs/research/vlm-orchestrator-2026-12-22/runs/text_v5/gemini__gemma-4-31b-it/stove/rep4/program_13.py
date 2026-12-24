from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the pot (kind 'cup')
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Find the stove. It's a flat slab, likely a 'tray' or the largest 'block'.
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The stove is the largest flat object
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        P = stove.P
        if len(P) == 0:
            return s.fail('perception')
            
        # Determine the top surface height (z_top) of the stove slab.
        # The slab is 12-16mm thick. Most points on top will be at z_top.
        z_vals = P[:, 2]
        # Use a histogram to find the most frequent Z value that is reasonably high
        counts, bins = np.histogram(z_vals, bins=100)
        # The surface is the most common Z, but we ignore the very highest peaks (the knob)
        z_max = np.max(z_vals)
        mask_below_knob = (z_vals < z_max - 0.01)
        z_surf_vals = z_vals[mask_below_knob]
        if len(z_surf_vals) == 0:
            return s.fail('perception')
        
        # The z_top is the most common value among surface points
        counts_surf, bins_surf = np.histogram(z_surf_vals, bins=100)
        z_top = bins_surf[np.argmax(counts_surf)]

        # 1. Find the knob: the highest points.
        P_knob = P[P[:, 2] > z_top + 0.01]
        if len(P_knob) < 10:
            return s.fail('perception')
        knob_center = np.mean(P_knob[:, :2], axis=0)
        knob_top_z = np.max(P_knob[:, 2])

        # 2. Find the burner: a black disc (~3mm tall).
        # Burner and mark are in the range [z_top + 2mm, z_top + 6mm].
        P_bumps = P[(P[:, 2] > z_top + 0.002) & (P[:, 2] < z_top + 0.007)]
        # Separate burner (large) and mark (small) by distance from the knob.
        P_burner_cand = P_bumps[np.linalg.norm(P_bumps[:, :2] - knob_center, axis=1) > 0.05]
        if len(P_burner_cand) < 10:
            return s.fail('perception')
        
        # Fit circle to burner points.
        burner_rec = outline_circle(P_burner_cand[:, :2], c0=np.mean(P_burner_cand[:, :2], axis=0))
        burner_center = burner_rec.center if burner_rec else np.mean(P_burner_cand[:, :2], axis=0)
            
        # 3. Find the mark: small bump near the knob.
        P_mark_cand = P_bumps[np.linalg.norm(P_bumps[:, :2] - knob_center, axis=1) < 0.06]
        if len(P_mark_cand) < 5:
            return s.fail('perception')
        mark_center = np.mean(P_mark_cand[:, :2], axis=0)
        
        s.note(z_top=z_top, knob_center=knob_center, burner_center=burner_center, mark_center=mark_center)

    # Phase 2: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Pot underside goes to z_top + 0.003.
        dest_pot = place_at(burner_center, z=z_top + 0.003, hover=z_top + 0.05)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Phase 3: Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Determine current pointer direction.
        # The grip bar is the long axis of the knob's top face.
        P_knob_top = P[P[:, 2] > z_top + 0.015]
        pts_2d = P_knob_top[:, :2]
        centroid = np.mean(pts_2d, axis=0)
        centered_pts = pts_2d - centroid
        cov = np.cov(centered_pts.T)
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
        v_bar = eigenvectors[:, 1]  # Principal axis (the bar)
        
        # The pointer is the end of the bar near OFF (towards the robot).
        v_to_robot = -stove.center / np.linalg.norm(stove.center)
        v_pointer = v_bar if np.dot(v_bar, v_to_robot) > 0 else -v_bar
        
        # Target vector from knob center to mark.
        v_target = mark_center - knob_center
        v_target /= np.linalg.norm(v_target)
        
        curr_angle = math.atan2(v_pointer[1], v_pointer[0])
        targ_angle = math.atan2(v_target[1], v_target[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob's grip bar.
        # Offset from center to ensure we grip the bar, not the base.
        dist_to_grasp = 0.02 
        grasp_center = knob_center + dist_to_grasp * v_bar
        # Jaws close across the bar (perpendicular to v_bar).
        grasp_az = math.atan2(v_bar[1], v_bar[0]) + math.pi / 2.0
        
        plan = plan_grasp(r, grasp_center, width=0.02, top=knob_top_z, az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Rotate the knob using r.follow.
        start_theta = math.atan2(grasp_center[1] - knob_center[1], grasp_center[0] - knob_center[0])
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return knob_center + dist_to_grasp * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Maintain tangential grip (perpendicular to radius).
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=4.0)
        
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
