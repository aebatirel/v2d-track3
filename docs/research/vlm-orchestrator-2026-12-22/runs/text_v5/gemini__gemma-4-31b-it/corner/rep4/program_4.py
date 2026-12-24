from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked up, so it must be pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # We expect a small box, a big box, and two fence walls.
        candidates = sc.all('block') + sc.all('tray') + sc.all('board')
        if len(candidates) < 3:
            return s.fail('perception')

        # 1. The small box is the smallest of the lot.
        small_box = min(candidates, key=lambda p: p.length)
        
        # 2. The big box is square and around 11 cm.
        others = [p for p in candidates if p != small_box]
        # Filter for parts that could be the big box (length 10-13cm)
        box_candidates = [p for p in others if 0.10 <= p.length <= 0.13]
        if not box_candidates:
            # Fallback: pick the most square one among those > 10cm
            box_candidates = [p for p in others if p.length > 0.10]
            if not box_candidates:
                return s.fail('perception')
        
        big_box = min(box_candidates, key=lambda p: abs(p.length - p.width))
        
        # 3. The remaining parts are the walls.
        walls = [p for p in others if p != big_box]
        if len(walls) < 1:
            return s.fail('perception')

        # Identify inner corner and wall normals.
        # The inner faces point towards the big box.
        wall_info = []
        for w in walls:
            # Determine normal and center of the inner face.
            if w.kind == 'board':
                n = w.board.normal
                c = w.board.center
            else:
                n = w.normal
                c = w.center
            
            n = np.array(n)
            c = np.array(c)
            # Ensure normal points into the room (towards the big box)
            if np.dot(n, np.array(big_box.center) - c) < 0:
                n = -n
            
            wall_info.append({'n': n, 'c': c, 'd': np.dot(c, n)})

        # The back wall's normal is roughly radial to the base.
        # radial_vec = center / norm(center)
        best_dot = -1
        back_idx = 0
        for i, info in enumerate(wall_info):
            radial = info['c'] / np.linalg.norm(info['c'])
            dot = abs(np.dot(info['n'], radial))
            if dot > best_dot:
                best_dot = dot
                back_idx = i
        
        n_b = wall_info[back_idx]['n']
        d_b = wall_info[back_idx]['d']
        
        # The side wall is the other one.
        if len(wall_info) > 1:
            side_idx = 1 if back_idx == 0 else 0
            n_s = wall_info[side_idx]['n']
            d_s = wall_info[side_idx]['d']
        else:
            # If only one wall seen, we can't find the corner properly.
            return s.fail('perception')

        # Intersection of two lines x.n_b = d_b and x.n_s = d_s.
        # Since they are roughly orthogonal, C_inner = d_b*n_b + d_s*n_s.
        corner = d_b * n_b + d_s * n_s

    # The big box goal: centered such that it is flush against both walls.
    S = big_box.length
    p_goal = corner + (S/2) * n_b + (S/2) * n_s
    # Push height: slightly below the middle of the box to avoid tipping.
    z_push = 0.015 

    with step(r, 'push_big_box') as s:
        # Close the gripper to use the TCP as a pusher.
        r.open(0.0)
        
        def perform_push(current_center, target_center, push_normal):
            # Push from the side opposite to the push_normal.
            # TCP is at the face of the box.
            tcp_start = current_center + (S/2) * push_normal
            tcp_end = target_center + (S/2) * push_normal
            
            # 1. Approach the face of the box.
            r.move_line(np.r_[tcp_start + 0.02 * push_normal, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=0.5)
            # 2. Push the box to the goal.
            r.move_line(np.r_[tcp_end, z_push], topdown_R(0), T=2.0)
            # 3. Back off.
            r.move_line(np.r_[tcp_start + 0.02 * push_normal, z_push], topdown_R(0), T=1.0)

        # Strategy: push into back wall, then side wall, then back wall again for flushness.
        # First push: align with back wall.
        perform_push(np.array(big_box.center), p_goal, n_b)
        
        # Re-see the box to get current center.
        sc_u = see(r)
        big_box_u = sc_u.get(big_box) or sc_u.find('block', near=p_goal) or sc_u.find('tray', near=p_goal)
        if big_box_u is None:
            return s.fail('perception')
        
        # Second push: align with side wall.
        perform_push(np.array(big_box_u.center), p_goal, n_s)
        
        # Third push: final nudge to ensure it's flush against back wall.
        sc_u2 = see(r)
        big_box_u2 = sc_u2.get(big_box) or sc_u2.find('block', near=p_goal) or sc_u2.find('tray', near=p_goal)
        if big_box_u2:
            perform_push(np.array(big_box_u2.center), p_goal, n_b)
        
        r.home()

    with step(r, 'place_small_box') as s:
        # Now place the small box on top of the big box.
        sc_final = see(r)
        big_box_f = sc_final.find('block', near=p_goal) or sc_final.find('tray', near=p_goal)
        # Find the small box, excluding the big box.
        small_box_f = sc_final.find('block', exclude=(big_box_f if big_box_f else big_box))
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        dest = place_on(big_box_f, small_box_f)
        held, why = pick_for(r, small_box_f, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

