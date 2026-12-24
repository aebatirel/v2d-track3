from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    
    Strategy:
    1. Perceive the scene to find the pot and the stove.
    2. Analyze the stove's points (S.P) to find the burner, knob, and mark, 
       since they are likely merged into the 'tray' part by the vision system.
    3. Place the pot on the burner.
    4. Identify the current pointer direction and the target mark direction.
    5. Grasp the knob's grip bar and rotate it until the pointer aligns with the mark.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the pot (open cylinder)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Find the stove (the large flat slab)
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # The burner, mark, and knob are likely merged into the 'stove' part.
        # Use the stove's points to find the 'bumps' on the top surface.
        P = stove.P
        base_z = stove.top
        
        # Find points significantly above the base (knob, burner, mark)
        bumps = P[P[:, 2] > base_z + 0.002]
        if len(bumps) < 10:
            return s.fail('perception')
            
        # 1. Find the knob: the highest bump (the grip bar)
        knob_top_pts = bumps[bumps[:, 2] > base_z + 0.01]
        if len(knob_top_pts) < 5:
            return s.fail('perception')
        knob_center = np.mean(knob_top_pts[:, :2], axis=0)
        
        # 2. Find the burner: a disc-shaped bump (radius ~3cm, height ~3mm)
        # Filter points that are not part of the knob and are in the burner height range.
        burner_candidates = bumps[(bumps[:, 2] < base_z + 0.006) & 
                                  (bumps[:, 2] > base_z + 0.001)]
        # Remove points too close to the knob
        burner_pts = burner_candidates[np.linalg.norm(burner_candidates[:, :2] - knob_center, axis=1) > 0.06]
        if len(burner_pts) < 10:
            return s.fail('perception')
        burner_center = np.mean(burner_pts[:, :2], axis=0)
        
        # 3. Find the mark: a small bump near the knob (height ~4mm)
        mark_candidates = bumps[(bumps[:, 2] < base_z + 0.006) & 
                                (bumps[:, 2] > base_z + 0.001)]
        # Mark is near the knob but not the knob itself
        mark_pts = mark_candidates[(np.linalg.norm(mark_candidates[:, :2] - knob_center, axis=1) < 0.06) & 
                                   (np.linalg.norm(mark_candidates[:, :2] - knob_center, axis=1) > 0.01)]
        if len(mark_pts) < 5:
            # Fallback: if mark not found, we can't proceed accurately.
            return s.fail('perception')
        mark_center = np.mean(mark_pts[:, :2], axis=0)
        
        s.note(pot_id=pot.id, stove_id=stove.id, knob_center=knob_center, 
               burner_center=burner_center, mark_center=mark_center)

    # Step 2: Place the pot on the burner.
    with step(r, 'place_pot') as s:
        # The burner is a disc of height 3mm. Reference point for pot is its bottom.
        # We use place_at to define the destination.
        dest_pot = place_at(burner_center, z=base_z + 0.003, hover=base_z + 0.05)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Step 3: Turn the knob to the mark.
    with step(r, 'turn_knob') as s:
        # Find the knob's current orientation (grip bar axis)
        # We use the highest points to find the principal axis of the grip bar.
        pts_2d = knob_top_pts[:, :2]
        centroid = np.mean(pts_2d, axis=0)
        centered_pts = pts_2d - centroid
        # Use covariance matrix for principal component
        cov = np.cov(centered_pts.T)
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
        v_bar = eigenvectors[:, 1] # The direction of max variance (the bar)
        
        # Identify the "OFF" direction: the front edge of the stove faces the robot.
        # stove.normal is the vector across the long side.
        v_off = stove.normal if np.dot(stove.normal, -stove.center) > 0 else -stove.normal
        
        # The pointer is the nose at one end of the bar. 
        # At start, it's within 25 deg of OFF.
        pointer_vec = v_bar if np.dot(v_bar, v_off) > 0 else -v_bar
        
        # Target vector from knob center to mark.
        target_vec = mark_center - knob_center
        target_vec /= np.linalg.norm(target_vec)
        
        curr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        targ_angle = math.atan2(target_vec[1], target_vec[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob's grip bar. 
        # Grasp offset from center along the bar's axis.
        radius = 0.018
        grasp_center = knob_center + radius * v_bar
        # Grasp azimuth: jaws close across the bar.
        grasp_az = math.atan2(v_bar[1], v_bar[0]) + math.pi / 2.0
        
        plan = plan_grasp(r, grasp_center, width=0.03, top=np.max(knob_top_pts[:, 2]), az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Rotate the knob.
        start_theta = math.atan2(grasp_center[1] - knob_center[1], grasp_center[0] - knob_center[0])
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return knob_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Keep jaws tangential to the rotation.
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=4.0)
        
        r.open(0.05)
        r.home()

    return None

