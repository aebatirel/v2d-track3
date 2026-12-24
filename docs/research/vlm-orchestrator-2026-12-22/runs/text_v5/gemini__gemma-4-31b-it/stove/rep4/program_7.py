from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    """

    # Helper to turn a point cluster into a Part-like object
    def make_part(pts, kind='block'):
        p = np.array(pts)
        return type('Part', (), {
            'center': np.mean(p[:, :2], axis=0),
            'top': np.max(p[:, 2]),
            'P': p,
            'kind': kind,
            'id': 'dummy'
        })

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find the pot (an open cylinder)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # 2. Find the stove (the large flat slab)
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # 3. Identify burner, knob, and mark on the stove surface.
        # Find the flat top surface height of the stove.
        zs = stove.P[:, 2]
        hist, bins = np.histogram(zs, bins=50)
        stove_surface_z = bins[np.argmax(hist)]
        
        # Look for points above the surface.
        P_above = stove.P[stove.P[:, 2] > stove_surface_z + 0.003]
        if len(P_above) < 20:
            return s.fail('perception')

        # Cluster the points to separate burner, knob, and mark.
        clusters_pts = objects(P_above)
        if len(clusters_pts) < 3:
            # Try to be more lenient or fail.
            return s.fail('perception')

        # Identify clusters by properties:
        # Knob is the tallest (grip bar is 12-15mm).
        knob_cluster = max(clusters_pts, key=lambda pts: np.max(np.array(pts)[:, 2]))
        
        # Others are burner (large black disc) and mark (small red dot).
        others = [c for c in clusters_pts if id(c) != id(knob_cluster)]
        sorted_others = sorted(others, key=len)
        mark_cluster = sorted_others[0]
        burner_cluster = sorted_others[-1]
        
        burner = make_part(burner_cluster)
        knob = make_part(knob_cluster)
        mark = make_part(mark_cluster)
        
        s.note(pot_id=pot.id, burner_center=burner.center, knob_center=knob.center, mark_center=mark.center)

    # Step 2: Place the pot on the burner.
    with step(r, 'place_pot') as s:
        # Burner is a disc; use place_on.
        # Since burner is a dummy Part, we ensure it has attributes the library needs.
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
        
        # Identify the pointer direction (axis of the grip bar).
        pts_2d = knob.P[:, :2]
        # Use furthest points in the knob cluster to find the bar's long axis.
        dist_sq = np.sum((pts_2d[:, None, :] - pts_2d[None, :, :])**2, axis=-1)
        idx1, idx2 = np.unravel_index(np.argmax(dist_sq), dist_sq.shape)
        bar_vec = pts_2d[idx2] - pts_2d[idx1]
        bar_vec /= np.linalg.norm(bar_vec)
        
        # Pointer OFF is towards the stove's front edge (approx robot base).
        # Pointer is the vector from knob axis through the nose.
        v_to_base = -k_center / np.linalg.norm(k_center)
        pointer_vec = bar_vec if np.dot(bar_vec, v_to_base) > 0 else -bar_vec
        
        # Target: vector from knob to mark.
        target_vec = m_center - k_center
        target_vec /= np.linalg.norm(target_vec)
        
        curr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        targ_angle = math.atan2(target_vec[1], target_vec[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob by the bar.
        # Grasp center is on the bar, offset from the knob axis.
        radius = 0.018
        grasp_center = k_center + radius * pointer_vec
        # Jaws close across the bar's width (perpendicular to the pointer axis).
        grasp_az = math.atan2(pointer_vec[1], pointer_vec[0]) + math.pi / 2.0
        
        # The grip bar is thin, so width=0.025m is a safe opening.
        plan = plan_grasp(r, grasp_center, width=0.025, top=knob.top, az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Execute circular rotation using r.follow.
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Keep jaws square to the bar (tangent to the arc).
            return topdown_R(theta + math.pi / 2.0)
            
        # Turn the knob slowly.
        r.follow(p_fn, R_fn, T=4.0)
        
        # Release and return home.
        r.open(0.05)
        r.home()

    return None

