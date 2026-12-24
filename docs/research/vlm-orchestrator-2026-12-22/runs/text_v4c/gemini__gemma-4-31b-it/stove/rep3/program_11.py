from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    The burner, knob, and mark are small and may be merged with the stove top
    in the high-level 'see' output. We use RGB data to locate them.
    """

    def get_cluster_center(pts):
        if len(pts) == 0: return None
        return np.mean(pts, axis=0)

    def cluster_points(pts, dist=0.02):
        if len(pts) == 0: return []
        # Subsample for speed
        step = max(1, len(pts) // 1000)
        s_pts = pts[::step]
        clusters = []
        visited = np.zeros(len(s_pts), dtype=bool)
        for i in range(len(s_pts)):
            if visited[i]: continue
            c = []
            q = [i]
            visited[i] = True
            while q:
                idx = q.pop()
                c.append(s_pts[idx])
                # Check distance to others
                dists = np.linalg.norm(s_pts - s_pts[idx], axis=1)
                close = np.where(dists < dist)[0]
                for j in close:
                    if not visited[j]:
                        visited[j] = True
                        q.append(j)
            clusters.append(np.array(c))
        return clusters

    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        stove = sc.find('tray')
        if stove is None:
            all_blocks = sc.all('block')
            stove = sorted(all_blocks, key=lambda b: b.radius)[-1] if all_blocks else None

        if pot is None or stove is None:
            return s.fail('perception')

        # Using RGB to find burner, knob, and mark
        rgb, P = r.look()
        
        # Burner and Knob: Dark points
        dark_mask = (rgb[:,0] < 110) & (rgb[:,1] < 110) & (rgb[:,2] < 110)
        dark_pts = P[dark_mask]
        dark_clusters = cluster_points(dark_pts)
        
        if len(dark_clusters) < 2:
            # If they are merged, we might need a smaller distance or a different approach.
            # But typically burner and knob are separated.
            return s.fail('perception')
        
        # Burner is the largest cluster, Knob is the other significant one
        sorted_clusters = sorted(dark_clusters, key=len, reverse=True)
        burner_center = get_cluster_center(sorted_clusters[0])
        knob_center = get_cluster_center(sorted_clusters[1])
        
        # Mark: Red points
        red_mask = (rgb[:,0] > 140) & (rgb[:,1] < 110) & (rgb[:,2] < 110)
        red_pts = P[red_mask]
        mark_center = get_cluster_center(red_pts)
        
        # Pointer: White points near knob
        white_mask = (rgb[:,0] > 190) & (rgb[:,1] > 190) & (rgb[:,2] > 190)
        white_pts = P[white_mask]
        if len(white_pts) > 0:
            dists_to_knob = np.linalg.norm(white_pts - knob_center, axis=1)
            near_white = white_pts[dists_to_knob < 0.05]
            pointer_center = get_cluster_center(near_white)
        else:
            pointer_center = None

        if burner_center is None or knob_center is None or mark_center is None or pointer_center is None:
            return s.fail('perception')
        
        s.note(burner=burner_center, knob=knob_center, mark=mark_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is approx 3mm tall on top of the stove.
        # The pot is a cup; its underside should sit on the burner.
        burner_top = stove.top + 0.003
        dest = place_at(burner_center, z=burner_top)
        
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Calculate azimuths
        curr_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        delta_theta = wrap(target_az - curr_az)
        
        # Grasp the knob's grip bar (aligned with pointer).
        # Jaws should be perpendicular to the bar.
        grasp_az = curr_az + math.pi/2
        
        # Knob height: base 6mm + bar 15mm = 21mm.
        # Grasp at the top.
        knob_top = stove.top + 0.021
        plan = plan_grasp(r, center=knob_center, width=0.04, top=knob_top, z=stove.top, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Current TCP state
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_center
        z_tcp = p_start[2]
        
        # Move in an arc
        num_steps = 10
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_center[0] + v_rot[0], knob_center[1] + v_rot[1], z_tcp])
            # Maintain tangential orientation
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.4)
            
        let_go(r, held_knob)

    return None

ACTION: TEST
