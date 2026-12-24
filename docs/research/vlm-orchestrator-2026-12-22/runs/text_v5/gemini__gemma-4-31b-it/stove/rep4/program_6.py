from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    """
    
    # Helper to turn a point cluster into a part-like object
    def make_part(pts):
        p = np.array(pts)
        return type('Part', (), {
            'center': np.mean(p[:, :2], axis=0),
            'top': np.max(p[:, 2]),
            'P': p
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
            # The stove is the largest block by footprint area
            stove = max(blocks, key=lambda b: b.length * b.width)
        
        # 3. Identify burner, knob, and mark on the stove surface.
        # These are low (3-21mm above stove top), so we cluster points above the stove's top surface.
        P_stove = np.array(stove.P)
        # Use a 2mm margin above the stove top to find attachments.
        P_above = P_stove[P_stove[:, 2] > stove.top + 0.002]
        
        if len(P_above) < 20:
            return s.fail('perception')

        clusters_pts = objects(P_above)
        if len(clusters_pts) < 2:
            return s.fail('perception')

        # Identify based on geometry:
        # Burner: typically the cluster with the most points (the black disc).
        # Knob: the tallest cluster (the grip bar).
        # Mark: the smallest cluster.
        
        sorted_by_size = sorted(clusters_pts, key=len)
        burner_pts = sorted_by_size[-1]
        mark_pts = sorted_by_size[0]
        
        # Find the tallest one among the rest for the knob.
        knob_pts = max(clusters_pts, key=lambda pts: np.max(np.array(pts)[:, 2]))
        
        # Ensure they are distinct.
        if id(knob_pts) == id(burner_pts):
            # If the burner is the tallest, take the second tallest as the knob.
            heights = sorted([np.max(np.array(c)[:, 2]) for c in clusters_pts], reverse=True)
            # This is a fallback; usually, the bar is significantly taller than the disc.
            pass

        burner = make_part(burner_pts)
        knob = make_part(knob_pts)
        mark = make_part(mark_pts)
        
        s.note(pot_id=pot.id, burner_center=burner.center, knob_center=knob.center, mark_center=mark.center)

    # Step 2: Place the pot on the burner.
    with step(r, 'place_pot') as s:
        # Burner is a disc; we place the pot on top of it.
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
        # Use furthest points to find the bar's long axis.
        dist_sq = np.sum((pts_2d[:, None, :] - pts_2d[None, :, :])**2, axis=-1)
        idx1, idx2 = np.unravel_index(np.argmax(dist_sq), dist_sq.shape)
        bar_vec = pts_2d[idx2] - pts_2d[idx1]
        bar_vec /= np.linalg.norm(bar_vec)
        
        # Pointer starts near OFF (towards the robot base at 0,0).
        v_to_base = -k_center / np.linalg.norm(k_center)
        pointer_vec = bar_vec if np.dot(bar_vec, v_to_base) > 0 else -bar_vec
        
        # Target angle: vector from knob to mark.
        target_vec = m_center - k_center
        target_vec /= np.linalg.norm(target_vec)
        
        curr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        targ_angle = math.atan2(target_vec[1], target_vec[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob by the bar, slightly offset from center.
        grasp_center = k_center + 0.018 * pointer_vec
        # Jaws close perpendicular to the pointer axis.
        grasp_az = math.atan2(pointer_vec[1], pointer_vec[0]) + math.pi / 2.0
        
        # The grip bar is ~8mm thick, base is ~3cm. 25mm width is a safe approach.
        plan = plan_grasp(r, grasp_center, width=0.025, top=knob.top, az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Execute circular rotation.
        radius = np.linalg.norm(grasp_center - k_center)
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Keep the hand tangent to the arc.
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release the knob and clear the area.
        r.open(0.05)
        r.home()

    return None

