from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    
    Scene:
    - Fence: Two walls (back wall and side wall) forming a right angle.
    - Big box: Too wide to pick, must be pushed. (Seen as 'tray' due to size/height)
    - Small box: A cube. (Seen as 'block')
    """
    r.home()
    
    # 1. Perception: Identify the boxes and the fence
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The small box is the only 'block'
        small_box = sc.find('block')
        if small_box is None:
            return s.fail('perception')
            
        # The big box and the fence walls are likely 'tray's (low, long)
        trays = sc.all('tray')
        if len(trays) < 3:
            # If not enough trays, some might be identified as 'block'
            # but the problem description implies they fit the tray criteria.
            return s.fail('perception')
        
        # The big box is the tray that is most square
        big_box = min(trays, key=lambda t: abs(t.length - t.width))
        
        # The other trays are the fence walls
        walls = [t for t in trays if t != big_box]
        if len(walls) < 2:
            return s.fail('perception')
        
        # Distinguish back wall (B) and side wall (S)
        # Back wall runs roughly square to the arm's reach (axis is roughly [0, 1] or [0, -1])
        w1, w2 = walls[0], walls[1]
        if abs(w1.axis[0]) < abs(w2.axis[0]):
            wall_B, wall_S = w1, w2
        else:
            wall_B, wall_S = w2, w1

        # Find the corner C where the walls meet (approximate by closest points)
        # Use a sampling of points from the fence parts
        min_dist = float('inf')
        P_B = wall_B.P[:, :2]
        P_S = wall_S.P[:, :2]
        pB_best, pS_best = P_B[0], P_S[0]
        for pb in P_B[::10]:
            for ps in P_S[::10]:
                d = np.linalg.norm(pb - ps)
                if d < min_dist:
                    min_dist = d
                    pB_best, pS_best = pb, ps
        C = (pB_best + pS_best) / 2.0
        
        # Calculate normals pointing away from the walls (towards the robot's workspace)
        # Normal is perpendicular to the axis.
        def get_away_normal(wall):
            axis = wall.axis
            normal = np.r_[-axis[1], axis[0]]
            # The normal should point generally towards the origin (workspace center)
            # relative to the wall's position.
            if np.dot(normal, -wall.center) < 0:
                normal = -normal
            return normal

        n_B_away = get_away_normal(wall_B)
        n_S_away = get_away_normal(wall_S)
        
        # Target center for the big box: flush in the corner.
        # We add half the box width + half the wall thickness (approx 0.5cm) from the corner C.
        W = big_box.length
        # The target center is where the big box is flush against both inner walls.
        # C is on the surface of the walls; inner corner is slightly offset by wall thickness.
        # We approximate the target relative to the meeting point C.
        c_target = C + (W/2 + 0.005) * n_B_away + (W/2 + 0.005) * n_S_away

    # 2. Pushing the Big Box
    # Use the open gripper to push the big box towards the target center.
    r.open(0.08)
    push_z = 0.02 # Mid-height of the big box to prevent tipping
    
    with step(r, 'push_big_box') as s1:
        b_start = big_box.center
        v_push = (c_target - b_start) / np.linalg.norm(c_target - b_start)
        
        # Start slightly behind the box and end slightly beyond the target to ensure it's flush.
        offset = 0.05
        p_start = b_start - offset * v_push
        # Push slightly past c_target to ensure it's flush against the walls.
        p_end = c_target - 0.02 * v_push
        
        # Move to push position, push, and retreat.
        r.move_line(np.r_[p_start, push_z + 0.02], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[p_end, push_z + 0.02], topdown_R(0), 1.0)
        r.home()

    # 3. Placing the Small Box on top of the Big Box
    with step(r, 'stack_small_box') as s2:
        sc_final = see(r)
        # Find the big box at its new position
        base = sc_final.find('tray', near=c_target)
        if base is None:
            # Fallback to any tray near target
            trays_final = sc_final.all('tray')
            if not trays_final:
                return s2.fail('perception')
            base = min(trays_final, key=lambda t: np.linalg.norm(t.center - c_target))
        
        # Find the small box again
        small = sc_final.find('block')
        if small is None:
            return s2.fail('perception')
        
        # Plan placement on top of the big box (place_on centers on the base)
        dest = place_on(base, small)
        
        # Pick the small box for the destination
        held, why = pick_for(r, small, dest)
        if held is None:
            return s2.fail(why)
        
        # Put the small box on top of the big box
        why = put(r, held, dest)
        if why:
            return s2.fail(why)

    return None
