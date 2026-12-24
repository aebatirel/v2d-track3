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
            
        # The stove is likely a 'block' (slab). 
        # We look for the largest block, as the stove is the main object besides the pot.
        blocks = sc.all('block')
        if not blocks:
            # Try tray as backup
            stove = sc.find('tray')
            if stove is None:
                return s.fail('perception')
        else:
            # Stove is the largest block
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        P = stove.P
        if len(P) == 0:
            return s.fail('perception')
            
        # The stove slab's surface height.
        # Use the median Z of all points as a baseline for the slab.
        z_surf = np.median(P[:, 2])

        # 1. Find the knob: the highest points on the stove.
        # Knob base is 6mm, bar is 12-15mm. total height is ~20-30mm above slab.
        P_knob = P[P[:, 2] > z_surf + 0.015]
        if len(P_knob) < 10:
            return s.fail('perception')
        knob_center = np.mean(P_knob[:, :2], axis=0)
        knob_top_z = np.max(P_knob[:, 2])

        # 2. Find the burner and mark: small bumps (3-4mm tall) on the slab.
        # We look for points just above the surface but below the knob's main body.
        P_bumps = P[(P[:, 2] > z_surf + 0.002) & (P[:, 2] < z_surf + 0.008)]
        if len(P_bumps) < 10:
            return s.fail('perception')
        
        # Separate burner (large disc) and mark (small dot) by distance from the knob.
        # Burner center is 5-15cm from knob center typically.
        # Mark is 1cm outside knob base (base radius ~1.5cm).
        P_mark_cand = P_bumps[np.linalg.norm(P_bumps[:, :2] - knob_center, axis=1) < 0.05]
        P_burner_cand = P_bumps[np.linalg.norm(P_bumps[:, :2] - knob_center, axis=1) >= 0.05]
        
        if len(P_burner_cand) < 10:
            return s.fail('perception')
        
        # Fit circle to burner points.
        burner_rec = outline_circle(P_burner_cand[:, :2], c0=np.mean(P_burner_cand[:, :2], axis=0))
        burner_center = burner_rec.center if burner_rec else np.mean(P_burner_cand[:, :2], axis=0)
            
        if len(P_mark_cand) < 5:
            return s.fail('perception')
        mark_center = np.mean(P_mark_cand[:, :2], axis=0)
        
        s.note(z_surf=z_surf, knob_center=knob_center, burner_center=burner_center, mark_center=mark_center)

    # Phase 2: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner is ~3mm tall. Reference point (underside) goes to z_surf + 0.003.
        dest_pot = place_at(burner_center, z=z_surf + 0.003, hover=z_surf + 0.05)
        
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
        P_knob_top = P[P[:, 2] > z_surf + 0.02]
        pts_2d = P_knob_top[:, :2]
        centroid = np.mean(pts_2d, axis=0)
        centered_pts = pts_2d - centroid
        cov = np.cov(centered_pts.T)
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
        v_bar = eigenvectors[:, 1]  # Principal axis (the bar)
        
        # The pointer is at one end of the bar. At start, pointer is near OFF.
        # OFF is the direction towards the arm's base (stove's front edge).
        v_to_robot = -knob_center / np.linalg.norm(knob_center)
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
        # Offset from center to grip the bar.
        dist_to_grasp = 0.02 
        grasp_center = knob_center + dist_to_grasp * v_pointer
        # Jaws close across the bar (perpendicular to v_pointer).
        grasp_az = math.atan2(v_pointer[1], v_pointer[0]) + math.pi / 2.0
        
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

