from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    
    The stove is a flat slab. The burner, knob, and mark are small features on it.
    We identify these by analyzing the points of the stove part.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the pot (cup)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Find the stove. It's likely the largest tray or block.
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        P = stove.P
        if len(P) == 0:
            return s.fail('perception')
            
        # The stove is a slab with things on top.
        # z_top is the height of the slab's top surface.
        # Since the slab is 12-16mm thick, we look for the most common Z near the top.
        z_vals = P[:, 2]
        z_min = np.min(z_vals)
        z_max = np.max(z_vals)
        
        # The surface of the slab is where most points are concentrated near the top
        # but below the knob's height.
        # We use a histogram-like approach: find the densest Z-band.
        counts, bins = np.histogram(z_vals, bins=50)
        # The slab surface is typically the highest high-density region below z_max - 1cm
        idx = np.argmax(counts[counts > 0]) # Simplification: most common Z
        # Better: look for the most common Z in the range [z_min, z_max - 0.01]
        mask_surface = (z_vals < z_max - 0.01)
        surface_z_vals = z_vals[mask_surface]
        if len(surface_z_vals) == 0:
            return s.fail('perception')
        
        # Use a simple median of the top 30% of the "surface" points as z_top
        sorted_surf = np.sort(surface_z_vals)
        z_top = sorted_surf[int(len(sorted_surf) * 0.8)]

        # 1. Find the knob: the highest points.
        P_knob = P[P[:, 2] > z_top + 0.01]
        if len(P_knob) < 5:
            return s.fail('perception')
        knob_center = np.mean(P_knob[:, :2], axis=0)
        knob_top_z = np.max(P_knob[:, 2])

        # 2. Find the burner: a disc-like bump (~3mm tall).
        # Burner points are above the surface but below the knob base.
        P_bumps = P[(P[:, 2] > z_top + 0.002) & (P[:, 2] < z_top + 0.006)]
        # Filter out points near the knob center to isolate the burner and mark
        P_away_from_knob = P_bumps[np.linalg.norm(P_bumps[:, :2] - knob_center, axis=1) > 0.04]
        if len(P_away_from_knob) < 10:
            return s.fail('perception')
        
        # Use outline_circle on the burner points
        burner_rec = outline_circle(P_away_from_knob[:, :2], c0=np.mean(P_away_from_knob[:, :2], axis=0))
        if burner_rec is None:
            # Fallback to mean
            burner_center = np.mean(P_away_from_knob[:, :2], axis=0)
        else:
            burner_center = burner_rec.center
            
        # 3. Find the mark: a small bump near the knob.
        P_near_knob = P_bumps[np.linalg.norm(P_bumps[:, :2] - knob_center, axis=1) < 0.06]
        if len(P_near_knob) < 5:
            return s.fail('perception')
        mark_center = np.mean(P_near_knob[:, :2], axis=0)
        
        s.note(z_top=z_top, knob_center=knob_center, burner_center=burner_center, mark_center=mark_center)

    # Step 2: Place the pot on the burner.
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Reference point for pot is its bottom.
        dest_pot = place_at(burner_center, z=z_top + 0.003, hover=z_top + 0.05)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Step 3: Turn the knob to the mark.
    with step(r, 'turn_knob') as s:
        # Find the knob's grip bar axis using PCA of the highest points.
        P_knob_top = P[P[:, 2] > z_top + 0.015]
        pts_2d = P_knob_top[:, :2]
        centroid = np.mean(pts_2d, axis=0)
        centered_pts = pts_2d - centroid
        cov = np.cov(centered_pts.T)
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
        v_bar = eigenvectors[:, 1]  # Direction of maximum variance (the bar)
        
        # Identify the pointer direction. 
        # The pointer is the end of the bar that starts near OFF (towards the robot).
        # Stove front edge faces the base.
        v_to_robot = -stove.center / np.linalg.norm(stove.center)
        # v_off is the unit vector of the stove's short axis pointing to robot.
        v_off = stove.normal if np.dot(stove.normal, v_to_robot) > 0 else -stove.normal
        
        # Pointer is the end of the bar that points towards v_off at the start.
        v_pointer = v_bar if np.dot(v_bar, v_off) > 0 else -v_bar
        
        # Target vector: knob center to mark.
        v_target = mark_center - knob_center
        v_target /= np.linalg.norm(v_target)
        
        curr_angle = math.atan2(v_pointer[1], v_pointer[0])
        targ_angle = math.atan2(v_target[1], v_target[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob's grip bar. 
        # We grasp slightly offset from the center along the bar.
        dist_to_grasp = 0.02 
        grasp_center = knob_center + dist_to_grasp * v_bar
        # Jaws close across the bar (perpendicular to v_bar).
        grasp_az = math.atan2(v_bar[1], v_bar[0]) + math.pi / 2.0
        
        plan = plan_grasp(r, grasp_center, width=0.03, top=knob_top_z, az=grasp_az)
        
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
            # Keep jaws tangential to the rotation.
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=5.0)
        
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
