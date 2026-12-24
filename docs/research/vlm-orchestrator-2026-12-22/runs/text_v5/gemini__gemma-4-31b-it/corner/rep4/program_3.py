from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked up, so it must be pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # Candidates for boxes and walls (both can be blocks or trays)
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')

        # 1. Small box is the smallest
        small_box = min(candidates, key=lambda p: p.length)
        
        # 2. Among the others, the big box is the most square
        others = [p for p in candidates if p != small_box]
        big_box = min(others, key=lambda p: abs(p.length - p.width))
        
        # 3. Remaining parts are the walls
        walls = [p for p in others if p != big_box]
        if len(walls) < 1:
            return s.fail('perception')

        # Identification of back and side walls
        # The back wall is roughly square to the arm's reach (normal is radial)
        # The side wall runs from the back wall towards the base (axis is radial)
        def get_props(p):
            if p.kind == 'board':
                return p.board.center, p.board.axis, p.board.normal, p.board.gap # gap as thickness
            elif p.box:
                return p.box.center, p.box.u, p.box.v, p.box.size[1]
            else:
                # fallback to part's own axis and normal
                return p.center, p.axis, p.normal, 0.01

        wall_data = [get_props(w) for w in walls]
        
        # Identify back wall by normal alignment with radial vector from base
        best_dot = -1
        back_idx = 0
        for i, (center, axis, normal, thick) in enumerate(wall_data):
            radial = np.array(center) / np.linalg.norm(center)
            dot = abs(np.dot(normal, radial))
            if dot > best_dot:
                best_dot = dot
                back_idx = i
        
        C_b, a_b, n_b, T_b = wall_data[back_idx]
        C_b, a_b, n_b = np.array(C_b), np.array(a_b), np.array(n_b)
        
        # Side wall is the other one
        side_idx = (back_idx + 1) % len(walls) if len(walls) > 1 else back_idx
        C_s, a_s, n_s, T_s = wall_data[side_idx]
        C_s, a_s, n_s = np.array(C_s), np.array(a_s), np.array(n_s)

        # Ensure normals point into the room (towards the big box)
        if np.dot(n_b, np.array(big_box.center) - C_b) < 0:
            n_b = -n_b
        if np.dot(n_s, np.array(big_box.center) - C_s) < 0:
            n_s = -n_s

        # Find inner corner C (intersection of inner faces)
        # Back wall inner edge endpoints
        L_b = walls[back_idx].length
        p1 = C_b + (L_b/2)*a_b + (T_b/2)*n_b
        p2 = C_b - (L_b/2)*a_b + (T_b/2)*n_b
        corner = p1 if np.linalg.norm(p1 - C_s) < np.linalg.norm(p2 - C_s) else p2

    # Setup pushing goal
    S = big_box.length
    p_goal = corner + (S/2)*n_b + (S/2)*n_s
    z_push = big_box.top / 2

    with step(r, 'push_big_box') as s:
        r.open(0.0)  # Close gripper to push with TCP
        
        def perform_push(start_center, target_center, push_normal):
            # Approach: move to face of the box, then push
            tcp_start = start_center + (S/2)*push_normal
            tcp_end = target_center + (S/2)*push_normal
            # Safe approach to avoid tipping
            r.move_line(np.r_[tcp_start + 0.02*push_normal, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end, z_push], topdown_R(0), T=2.0)
            # Back off
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=1.0)

        # 1. Push towards back wall (aligns with back wall)
        perform_push(np.array(big_box.center), p_goal, n_b)
        
        # Look again to update center
        sc_u = see(r)
        big_box_u = sc_u.get(big_box) or sc_u.find('block', near=p_goal) or sc_u.find('tray', near=p_goal)
        if big_box_u is None:
            return s.fail('perception')
        
        # 2. Push towards side wall (aligns with side wall)
        perform_push(np.array(big_box_u.center), p_goal, n_s)
        
        # 3. Final nudge towards back wall to ensure it's flush
        sc_u2 = see(r)
        big_box_u2 = sc_u2.get(big_box) or sc_u2.find('block', near=p_goal) or sc_u2.find('tray', near=p_goal)
        if big_box_u2:
            perform_push(np.array(big_box_u2.center), p_goal, n_b)
        
        r.home()

    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Find the big box and small box again
        big_box_f = sc_final.find('block', near=p_goal) or sc_final.find('tray', near=p_goal)
        small_box_f = sc_final.find('block', exclude=(big_box_f if big_box_f else big_box))
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        # Place small box on top of the big box
        dest = place_on(big_box_f, small_box_f)
        held, why = pick_for(r, small_box_f, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
