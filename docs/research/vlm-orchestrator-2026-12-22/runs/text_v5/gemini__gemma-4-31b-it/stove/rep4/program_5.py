from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    The burner, knob, and mark are on the stove top and may be clustered with it.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # The pot is an open cylinder, seen as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # The stove is a flat slab. It might be seen as a 'tray' (low and flat) 
        # or a 'block'.
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                # The stove is the largest block on the table.
                stove = max(blocks, key=lambda b: b.length * b.width)
        
        if stove is None:
            return s.fail('perception')

        # The burner, knob, and mark are likely merged into the stove's point cloud
        # because they are very low (3-15mm above the stove top).
        # We find them by clustering points that are above the stove's top surface.
        P_stove = np.array(stove.P)
        # Filter points above the stove's top (with a small margin for noise).
        P_above = P_stove[P_stove[:, 2] > stove.top + 0.002]
        
        if len(P_above) < 10:
            return s.fail('perception')

        # Cluster the points above the stove top into the three attachments.
        clusters_pts = objects(P_above)
        if len(clusters_pts) < 3:
            # If we don't see all 3, we might be missing the mark (it's very small).
            # We'll try to proceed if we have at least 2 (burner and knob).
            if len(clusters_pts) < 2:
                return s.fail('perception')
        
        # Identify the attachments based on their geometry/point count.
        # 1. Mark: Smallest number of points.
        # 2. Burner: Largest radius/point count among remaining.
        # 3. Knob: The other one (tallest).
        
        sorted_clusters = sorted(clusters_pts, key=len)
        
        # Use simple indices if we have at least 3.
        if len(sorted_clusters) >= 3:
            mark_pts = sorted_clusters[0]
            # Distinguish burner and knob by the z-height of the highest point.
            # Knob has a grip bar (up to 21mm total), burner is 3mm.
            remaining = sorted_clusters[1:]
            # Sort the remaining two by their max height.
            remaining_sorted = sorted(remaining, key=lambda pts: np.max(np.array(pts)[:, 2]))
            burner_pts = remaining_sorted[0]
            knob_pts = remaining_sorted[1]
        else:
            # Only 2 found. Likely burner and knob.
            remaining = sorted_clusters
            remaining_sorted = sorted(remaining, key=lambda pts: np.max(np.array(pts)[:, 2]))
            burner_pts = remaining_sorted[0]
            knob_pts = remaining_sorted[1]
            mark_pts = None # We might fail later if the mark is missing.

        def get_info(pts):
            p_arr = np.array(pts)
            center = np.mean(p_arr[:, :2], axis=0)
            top = np.max(p_arr[:, 2])
            return type('Part', (), {'center': center, 'top': top, 'P': p_arr})

        burner = get_info(burner_pts)
        knob = get_info(knob_pts)
        mark = get_info(mark_pts) if mark_pts is not None else None
        
        if mark is None:
            # Try to find the mark in the original look's blocks if see() missed it.
            mark_block = sc.find('block', exclude=(stove, pot))
            if mark_block:
                mark = mark_block

        if mark is None:
            return s.fail('perception')
        
        s.note(pot=pot.id, burner_id='clustered', knob_id='clustered', mark_id='clustered')

    # Step 2: Place the pot on the burner.
    with step(r, 'place_pot') as s:
        # Place the pot's bottom on the burner's top surface.
        dest_pot = place_on(burner, pot, gap=0.002)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Step 3: Turn the knob to the mark.
    with step(r, 'turn_knob') as s:
        k_center = knob.center
        m_center = mark.center
        
        # The pointer is the direction from the knob's axis through the nose.
        # The nose is at one end of the grip bar.
        # Find the bar's axis by the furthest points in the knob's cluster.
        pts_2d = knob.P[:, :2]
        dist_sq = np.sum((pts_2d[:, None, :] - pts_2d[None, :, :])**2, axis=-1)
        idx1, idx2 = np.unravel_index(np.argmax(dist_sq), dist_sq.shape)
        bar_vec = pts_2d[idx2] - pts_2d[idx1]
        bar_vec /= np.linalg.norm(bar_vec)
        
        # The pointer is at one end. It starts near the OFF position (pointing towards robot).
        # Robot base is at [0, 0]. Vector from knob to base is -k_center.
        v_to_base = -k_center / np.linalg.norm(k_center)
        
        if np.dot(bar_vec, v_to_base) > 0:
            pointer_vec = bar_vec
        else:
            pointer_vec = -bar_vec
            
        # Target angle is the vector from knob to mark.
        target_vec = m_center - k_center
        target_vec /= np.linalg.norm(target_vec)
        
        curr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        targ_angle = math.atan2(target_vec[1], target_vec[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob by the bar.
        # Grasp offset along the pointer direction.
        grasp_center = k_center + 0.018 * pointer_vec
        # Jaws close perpendicular to the bar's axis.
        grasp_az = math.atan2(pointer_vec[1], pointer_vec[0]) + math.pi / 2.0
        
        # Approximate width of the bar/knob base.
        plan = plan_grasp(r, grasp_center, width=0.025, top=knob.top, az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Execute rotation.
        radius = np.linalg.norm(grasp_center - k_center)
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        
        def p_fn(u_val):
            theta = start_theta + u_val * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u_val):
            theta = start_theta + u_val * turn_angle
            # Hand stays tangent to the circular arc.
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and finish.
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
