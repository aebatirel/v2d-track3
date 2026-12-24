from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove knob to the red mark.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Find the stove (the largest flat block/tray)
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        if stove is None:
            return s.fail('perception')
            
        # 2. Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')

        # 3. Segment burner, knob, and mark from the point cloud
        # The stove top is the reference. Parts on it are above stove.top.
        P_all = sc.P_all
        z_thresh = stove.top + 0.002
        P_above = P_all[P_all[:, 2] > z_thresh]
        
        if len(P_above) < 100:
            return s.fail('perception')
            
        # Simple distance-based clustering for parts on the stove
        clusters = []
        for p in P_above:
            found = False
            for c in clusters:
                if np.linalg.norm(p[:2] - np.mean(c, axis=0)[:2]) < 0.025:
                    c.append(p)
                    found = True
                    break
            if not found:
                clusters.append([p])
        
        # Convert clusters to numpy arrays and filter small noise
        cluster_pts = [np.array(c) for c in clusters if len(c) > 20]
        if len(cluster_pts) < 3:
            # Fallback: if too few clusters, the mark might be small.
            # Try smaller noise filter.
            cluster_pts = [np.array(c) for c in clusters if len(c) > 5]

        if len(cluster_pts) < 3:
            return s.fail('perception')

        # Identify which cluster is which
        # Knob: highest points (grip bar)
        # Burner: largest cluster / round
        # Mark: smallest of the remaining
        
        # Sort by max height to find the knob
        cluster_pts.sort(key=lambda c: np.max(c[:, 2]), reverse=True)
        P_knob = cluster_pts[0]
        
        # Among the rest, the burner is the one with the most points
        others = cluster_pts[1:]
        others.sort(key=lambda c: len(c), reverse=True)
        P_burner = others[0]
        
        # The remaining smallest one is the mark
        P_mark = others[-1]
        
        K = np.mean(P_knob, axis=0)[:2]
        B = np.mean(P_burner, axis=0)[:2]
        M = np.mean(P_mark, axis=0)[:2]

    # 1. Place pot on burner
    with step(r, 'place_pot') as s:
        # The pot bottom is 3mm thick, burner is 3mm tall.
        # Put pot's underside at stove.top + 0.003
        place = place_at(B, z=stove.top + 0.003)
        held, why = pick_for(r, pot, place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, place)
        if why:
            return s.fail(why)

    # 2. Turn the knob
    with step(r, 'turn_knob') as s:
        # Identify pointer direction (v_ptr)
        # The grip bar is the high part of the knob
        P_bar = P_knob[P_knob[:, 2] > stove.top + 0.008]
        if len(P_bar) < 10:
            P_bar = P_knob # Fallback
            
        # Find the two ends of the bar (furthest from center K)
        dists = np.linalg.norm(P_bar[:, :2] - K, axis=1)
        # Find indices of points that are far from center
        far_pts = P_bar[dists > np.percentile(dists, 80)][:, :2]
        
        # The two ends of the bar
        end1 = np.mean(far_pts[np.linalg.norm(far_pts - far_pts[0], axis=1) < 0.01], axis=0)
        end2 = np.mean(far_pts[np.linalg.norm(far_pts - far_pts[-1], axis=1) < 0.01], axis=0)
        
        v1 = (end1 - K) / np.linalg.norm(end1 - K)
        v2 = (end2 - K) / np.linalg.norm(end2 - K)
        
        # Pointer is the end that starts near OFF (towards stove front)
        # Stove front is roughly -stove.center / norm(stove.center)
        v_front = -stove.center / np.linalg.norm(stove.center)
        v_ptr = v1 if np.dot(v1, v_front) > np.dot(v2, v_front) else v2
        
        # Target pointer direction (K to M)
        v_target = (M - K) / np.linalg.norm(M - K)
        
        # Angles
        cur_ang = np.arctan2(v_ptr[1], v_ptr[0])
        tar_ang = np.arctan2(v_target[1], v_target[0])
        diff = (tar_ang - cur_ang + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp at the pointer nose
        R_knob = np.linalg.norm(end1 - K) # approx radius
        p_grasp = K + v_ptr * R_knob
        # Grip bar is ~8mm thick. Grasp azimuth square to v_ptr.
        az_grasp = cur_ang + np.pi/2
        
        r.move_line(np.r_[p_grasp, np.max(P_knob[:, 2])], topdown_R(az_grasp), T=1.0)
        
        plan = plan_grasp(r, p_grasp, width=0.008, top=np.max(P_knob[:, 2]), z=np.max(P_knob[:, 2]), az=az_grasp)
        grab(r, plan)
        
        # Rotate in an arc
        def p_fn(u):
            theta = diff * u
            rot = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), -np.cos(theta)]]) # Logic below
            # Correct rotation matrix
            c, s_val = np.cos(theta), np.sin(theta)
            rot_mat = np.array([[c, -s_val], [s_val, c]])
            pos_xy = K + rot_mat @ (v_ptr * R_knob)
            return np.r_[pos_xy, np.max(P_knob[:, 2])]
            
        def R_fn(u):
            return topdown_R(cur_ang + diff * u + np.pi/2)
            
        r.follow(p_fn, R_fn, T=3.0)
        
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
