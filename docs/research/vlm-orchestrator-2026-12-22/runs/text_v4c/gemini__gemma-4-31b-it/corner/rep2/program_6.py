from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too large to be picked up, so it must be pushed.
    """
    
    # 1. Perception: Identify the big box, small box, and the fence.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify parts by size.
        # Big box: approx 11cm square.
        # Small box: approx 3-4cm cube.
        # Fence: L-shaped, long walls.
        big_box = None
        small_box = None
        fence = None
        
        for p in sc.all():
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            size_min = min(l, w)
            size_max = max(l, w)
            
            if size_min > 0.08 and size_max < 0.15:
                big_box = p
            elif size_max < 0.06:
                small_box = p
            else:
                # Likely the fence (L-shaped, so fit may be skewed)
                fence = p
        
        # If fence wasn't found in the 'else', check other parts if we have candidates
        if fence is None:
            for p in sc.all():
                if p != big_box and p != small_box:
                    fence = p

        if big_box is None or small_box is None or fence is None:
            return s.fail('perception')
            
        # Find the corner of the L-shaped fence using its points P.
        P_fence = np.array(fence.P)
        
        def find_best_line(points, iterations=100):
            best_line = None
            max_inliers = -1
            for _ in range(iterations):
                idx = np.random.choice(len(points), 2, replace=False)
                p1, p2 = points[idx[0]], points[idx[1]]
                vec = p2 - p1
                norm = np.linalg.norm(vec)
                if norm < 1e-4: continue
                u = vec / norm
                # Line: p1 + t*u. Distance from p to line: ||(p-p1) x u||
                # In 2D: dist = abs((p.x-p1.x)*u.y - (p.y-p1.y)*u.x)
                dists = np.abs((points[:, 0] - p1[0]) * u[1] - (points[:, 1] - p1[1]) * u[0])
                inliers = np.sum(dists < 0.01)
                if inliers > max_inliers:
                    max_inliers = inliers
                    best_line = (p1, u)
            return best_line, max_inliers

        # Find Wall 1
        line1, n_inliers1 = find_best_line(P_fence)
        if line1 is None: return s.fail('perception')
        p1, u1 = line1
        
        # Remove inliers of Line 1 and find Wall 2
        dists1 = np.abs((P_fence[:, 0] - p1[0]) * u1[1] - (P_fence[:, 1] - p1[1]) * u1[0])
        remaining = P_fence[dists1 >= 0.01]
        if len(remaining) < 2:
            # Fallback: search for a line perpendicular to u1
            # This happens if the walls are perfectly aligned or detection is poor
            u2 = np.array([-u1[1], u1[0]])
            p2 = P_fence[0] # Guess
        else:
            line2, _ = find_best_line(remaining)
            if line2 is None: return s.fail('perception')
            p2, u2 = line2

        # Intersection of two lines: p1 + t*u1 = p2 + s*u2
        # t*u1.x - s*u2.x = p2.x - p1.x
        # t*u1.y - s*u2.y = p2.y - p1.y
        mat = np.array([[u1[0], -u2[0]], [u1[1], -u2[1]]])
        rhs = p2 - p1
        try:
            sol = np.linalg.solve(mat, rhs)
            c_corner = p1 + sol[0] * u1
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Define normals pointing into the room
        n1_cand = np.array([-u1[1], u1[0]])
        n1 = n1_cand if np.dot(n1_cand, np.array(big_box.center) - c_corner) > 0 else -n1_cand
        n2_cand = np.array([-u2[1], u2[0]])
        n2 = n2_cand if np.dot(n2_cand, np.array(big_box.center) - c_corner) > 0 else -n2_cand
        
        # Back wall is roughly perpendicular to the vector from base to wall.
        # Faces arm's base within 12 degrees means normal is nearly aligned with c_corner vector.
        unit_corner = c_corner / np.linalg.norm(c_corner)
        if np.abs(np.dot(n1, unit_corner)) > np.abs(np.dot(n2, unit_corner)):
            n_back, n_side = n1, n2
        else:
            n_back, n_side = n2, n1
            
        w_box = big_box.width
        # Goal center: inner corner (c_corner + 0.005*n_back + 0.005*n_side) + (w/2)*n_back + (w/2)*n_side
        c_goal = c_corner + (w_box/2 + 0.005) * n_back + (w_box/2 + 0.005) * n_side
        
        s.note(c_goal=c_goal, n_back=n_back, n_side=n_side)

    # 2. Push big box into corner
    with step(r, 'push_big_box') as s:
        z_push = 0.02
        r.home()
        r.open(0.0)  # Use closed gripper as pusher
        
        c_box = np.array(big_box.center)
        push_off = w_box/2 + 0.03
        
        # Push 1: Against back wall
        p_start1 = c_box + push_off * n_back
        p_end1 = c_goal + push_off * n_back
        r.move_line(np.append(p_start1, z_push + 0.03), topdown_R(np.arctan2(n_back[1], n_back[0])), 1.0)
        r.move_line(np.append(p_start1, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 0.5)
        r.move_line(np.append(p_end1, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 2.0)
        
        # Push 2: Against side wall
        # Now we push from the side. We need a safe approach starting from the box's current (estimated) position.
        # We use the updated position (it should be at the back wall now).
        c_box_now = c_box + np.dot(c_goal - c_box, n_back) * n_back
        p_start2 = c_box_now + push_off * n_side
        p_end2 = c_goal + push_off * n_side
        r.move_line(np.append(p_start2, z_push + 0.03), topdown_R(np.arctan2(n_side[1], n_side[0])), 1.0)
        r.move_line(np.append(p_start2, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 0.5)
        r.move_line(np.append(p_end2, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 2.0)
        
        r.home()

    # 3. Stack small box
    with step(r, 'stack_small_box') as s:
        sc_final = see(r)
        # Find the big box again to get the precise center for placement.
        # It's the largest square-ish object.
        all_candidates = sc_final.all('tray') + sc_final.all('block')
        if not all_candidates:
            return s.fail('perception')
        big_box_final = max(all_candidates, key=lambda p: p.length if p.length else 0)
        
        small_box_final = sc_final.find('block', exclude=(big_box_final,))
        if small_box_final is None:
            # Fallback: find the smallest block/tray.
            small_box_final = min(all_candidates, key=lambda p: p.length if p.length else 0)
            if small_box_final == big_box_final:
                return s.fail('perception')
        
        dest = place_on(big_box_final, small_box_final)
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
