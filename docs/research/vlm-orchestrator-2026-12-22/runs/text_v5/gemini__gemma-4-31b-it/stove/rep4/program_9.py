from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    The stove is a flat slab, seen as a 'tray' or 'block'.
    The burner, knob, and mark are features on the stove's top surface.
    """

    # Helper to turn a point cluster into a Part-like object for place_on and geometric queries
    def make_part(pts, kind='block'):
        p = np.array(pts)
        # Find the center of the points (xy)
        center = np.mean(p[:, :2], axis=0)
        # The top is the maximum Z in the cluster
        top = np.max(p[:, 2])
        return type('Part', (), {
            'center': center,
            'top': top,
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
            # Stove is the largest block/tray in the scene
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # To identify the burner, knob, and mark, we look for points above the stove surface.
        # The stove surface Z is the median of its points.
        zs = np.sort(stove.P[:, 2])
        stove_surface_z = zs[len(zs) // 2]
        
        # Filter points that are at least 2mm above the surface.
        # We use stove.P because the features are part of the stove structure.
        mask = (stove.P[:, 2] > stove_surface_z + 0.002)
        P_above = stove.P[mask]
        
        if len(P_above) < 30:
            # Try looking at all scene points if the stove part didn't capture the features
            mask_all = (sc.P_all[:, 2] > stove_surface_z + 0.002)
            P_above = sc.P_all[mask_all]
            
        if len(P_above) < 30:
            return s.fail('perception')

        # Cluster the elevated points to separate burner, knob, and mark.
        clusters_pts = objects(P_above)
        if len(clusters_pts) < 3:
            # We might only see 2 clusters if the mark is too small or merged.
            # But let's require at least 3 for this logic.
            return s.fail('perception')

        # Identify clusters by characteristics:
        # Knob: Tallest cluster (grip bar is 12-15mm above base).
        knob_cluster = max(clusters_pts, key=lambda pts: np.max(np.array(pts)[:, 2]))
        
        # Others: Burner (largest footprint) and Mark (smallest footprint).
        others = [c for c in clusters_pts if id(c) != id(knob_cluster)]
        sorted_others = sorted(others, key=len)
        mark_cluster = sorted_others[0]
        burner_cluster = sorted_others[-1]
        
        burner = make_part(burner_cluster, kind='disc')
        knob = make_part(knob_cluster, kind='block')
        mark = make_part(mark_cluster, kind='block')
        
        s.note(pot_id=pot.id, burner_center=burner.center, knob_center=knob.center, mark_center=mark.center)

    # Step 2: Place the pot on the burner.
    with step(r, 'place_pot') as s:
        # Use place_on for the burner.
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
        
        # Determine the pointer direction.
        # The pointer is along the grip bar. We find the bar's long axis.
        pts_2d = knob.P[:, :2]
        # Use the two points furthest apart as the bar axis.
        # To avoid O(N^2), we sample points or use a bounding box approach.
        # With small clusters, O(N^2) is acceptable (N is usually < 1000).
        dists_sq = np.sum((pts_2d[:, None, :] - pts_2d[None, :, :])**2, axis=-1)
        idx1, idx2 = np.unravel_index(np.argmax(dists_sq), dists_sq.shape)
        bar_vec = pts_2d[idx2] - pts_2d[idx1]
        bar_vec /= np.linalg.norm(bar_vec)
        
        # The pointer is at one end of the bar.
        # At start, pointer points roughly towards the robot base (OFF direction).
        v_to_base = -k_center / np.linalg.norm(k_center)
        pointer_vec = bar_vec if np.dot(bar_vec, v_to_base) > 0 else -bar_vec
        
        # Target: vector from knob center to mark.
        target_vec = m_center - k_center
        target_vec /= np.linalg.norm(target_vec)
        
        curr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        targ_angle = math.atan2(target_vec[1], target_vec[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob's grip bar.
        # The bar is a rectangular prism. We grasp it perpendicularly to the pointer axis.
        radius = 0.020 # Grasp slightly away from center
        grasp_center = k_center + radius * pointer_vec
        grasp_az = math.atan2(pointer_vec[1], pointer_vec[0]) + math.pi / 2.0
        
        # Width for the bar: 8mm thick + clearance.
        plan = plan_grasp(r, grasp_center, width=0.03, top=knob.top, az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Circular motion to rotate the knob.
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Maintain tangent orientation.
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=4.0)
        
        # Release and return.
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
