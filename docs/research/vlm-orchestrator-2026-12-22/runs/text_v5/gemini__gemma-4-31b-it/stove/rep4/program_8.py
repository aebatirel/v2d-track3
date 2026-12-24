from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    The stove is a flat slab, likely seen as a 'tray' or 'block'.
    The burner, knob, and mark are small features on the stove's top surface.
    """

    # Helper to turn a point cluster into a Part-like object for place_on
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
            # Stove is the largest block
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # Identify features on the stove.
        # Use the median height of the stove points as the surface reference.
        # If the stove is seen as a 'tray', its points may include the walls and floor.
        # We use the median of the top 20% of points to find the top surface.
        zs = np.sort(stove.P[:, 2])
        stove_surface_z = zs[int(0.8 * len(zs))]
        
        # Look for points above the surface within the stove's footprint.
        # We use the total scene points to avoid missing things the library 
        # might not have assigned to the 'stove' part.
        cx, cy = stove.center
        # Rough footprint: based on length/width
        L = stove.length if hasattr(stove, 'length') else 0.2
        W = stove.width if hasattr(stove, 'width') else 0.15
        
        mask = (np.abs(sc.P_all[:, 0] - cx) < L/2 + 0.02) & \
               (np.abs(sc.P_all[:, 1] - cy) < W/2 + 0.02) & \
               (sc.P_all[:, 2] > stove_surface_z + 0.002)
        
        P_above = sc.P_all[mask]
        if len(P_above) < 20:
            return s.fail('perception')

        # Cluster the elevated points to separate burner, knob, and mark.
        clusters_pts = objects(P_above)
        if len(clusters_pts) < 3:
            return s.fail('perception')

        # Identify clusters:
        # Knob is the tallest (grip bar is 12-15mm).
        knob_cluster = max(clusters_pts, key=lambda pts: np.max(np.array(pts)[:, 2]))
        
        # Burner and mark are the others. 
        # Burner is a black disc (large), mark is a red dot (small).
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
        
        # Find the pointer direction of the knob.
        # Pointer is along the grip bar. Find the bar's long axis.
        pts_2d = knob.P[:, :2]
        # Use the pair of points furthest apart to define the bar axis.
        # For efficiency in Python, we sample or use a simpler heuristic.
        dists_sq = np.sum((pts_2d[:, None, :] - pts_2d[None, :, :])**2, axis=-1)
        idx1, idx2 = np.unravel_index(np.argmax(dists_sq), dists_sq.shape)
        bar_vec = pts_2d[idx2] - pts_2d[idx1]
        bar_vec /= np.linalg.norm(bar_vec)
        
        # The pointer is either bar_vec or -bar_vec.
        # At the start, the pointer is within 25 deg of OFF (towards stove front edge).
        # The stove front edge faces the robot base.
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
        # Grasp position: slightly offset from center along the pointer axis.
        radius = 0.020 
        grasp_center = k_center + radius * pointer_vec
        # Jaws close across the bar's width (perpendicular to pointer).
        grasp_az = math.atan2(pointer_vec[1], pointer_vec[0]) + math.pi / 2.0
        
        # Width for the bar: 8mm thick + clearance.
        plan = plan_grasp(r, grasp_center, width=0.03, top=knob.top, az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Execute the circular rotation.
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Keep jaws perpendicular to the radius (tangent to arc).
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=4.0)
        
        # Release and cleanup.
        r.open(0.05)
        r.home()

    return None

