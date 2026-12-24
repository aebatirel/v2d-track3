from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked up, so it must be pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Identify the small box: smallest length among blocks/trays.
        # The small box is ~3.5cm, big box ~11cm, walls ~11-15cm.
        sorted_by_size = sorted(all_parts, key=lambda p: p.length)
        small_box = sorted_by_size[0]
        
        # Identify the big box: roughly square, length ~11cm.
        # It could be a block or a tray based on the library's perception.
        big_box = None
        for p in all_parts:
            if p == small_box:
                continue
            if 0.10 < p.length < 0.13 and abs(p.length - p.width) < 0.02:
                big_box = p
                break
        
        if big_box is None:
            # Fallback: second smallest part if it's reasonably large
            big_box = sorted_by_size[1]

        # Fence walls: the remaining parts.
        walls = [p for p in all_parts if p != small_box and p != big_box]
        if len(walls) < 1:
            return s.fail('perception')

        # Identify back wall and side wall.
        # Back wall faces the arm's base (normal is roughly radial).
        back_wall = None
        side_wall = None
        
        # To get the wall's orientation, we use the board record if it exists, 
        # otherwise the block's box record.
        def get_wall_props(p):
            if p.kind == 'board':
                return p.board.center, p.board.axis, p.board.normal, 0.01
            elif p.box:
                # For a block, axis is the long side, normal is the short side.
                return p.box.center, p.box.u, p.box.v, p.box.size[1]
            else:
                return p.center, p.axis, p.normal, 0.01

        wall_props = [get_wall_props(w) for w in walls]
        
        # The back wall normal is most parallel to the radial vector from the base.
        best_dot = -1
        best_idx = 0
        for i, (center, axis, normal, thick) in enumerate(wall_props):
            radial = np.array(center) / np.linalg.norm(center)
            dot = abs(np.dot(normal, radial))
            if dot > best_dot:
                best_dot = dot
                best_idx = i
        
        back_wall_idx = best_idx
        side_wall_idx = (best_idx + 1) % len(walls) if len(walls) > 1 else best_idx
        
        # Get properties for calculating the corner and goal.
        C_b, a_b, n_b, T_b = wall_props[back_wall_idx]
        C_s, a_s, n_s, T_s = wall_props[side_wall_idx]
        
        # Ensure normals point INTO the room (towards the big box).
        if np.dot(n_b, np.array(big_box.center) - np.array(C_b)) < 0:
            n_b = -n_b
        if np.dot(n_s, np.array(big_box.center) - np.array(C_s)) < 0:
            n_s = -n_s
            
        # Find the inner corner C.
        # Corner is where the inner face of the back wall meets the inner face of the side wall.
        # Back wall inner line: C_b + t*a_b + (T_b/2)*n_b
        # Side wall inner line: C_s + u*a_s + (T_s/2)*n_s
        # We find the intersection. For simplicity, since they are perpendicular:
        # Corner C is the endpoint of the back wall closest to the side wall's axis.
        # The back wall extends L/2 along a_b.
        L_b = walls[back_wall_idx].length
        p1 = np.array(C_b) + (L_b/2)*np.array(a_b) + (T_b/2)*np.array(n_b)
        p2 = np.array(C_b) - (L_b/2)*np.array(a_b) + (T_b/2)*np.array(n_b)
        dist1 = np.linalg.norm(p1 - np.array(C_s))
        dist2 = np.linalg.norm(p2 - np.array(C_s))
        corner = p1 if dist1 < dist2 else p2

    S = big_box.length
    p_goal = corner + (S/2)*n_b + (S/2)*n_s
    z_push = big_box.top / 2

    with step(r, 'push_big_box') as s:
        r.open(0.0)  # Close gripper to push with the TCP
        
        # We push the box towards the back wall, then towards the side wall.
        # To push towards the wall, the TCP must be on the opposite side.
        
        # 1. Push towards back wall.
        curr_center = np.array(big_box.center)
        tcp_start_1 = curr_center + (S/2)*n_b
        tcp_end_1 = p_goal + (S/2)*n_b
        
        r.move_line(np.r_[tcp_start_1, z_push], topdown_R(0), T=1.0)
        r.move_line(np.r_[tcp_end_1, z_push], topdown_R(0), T=2.0)
        
        # Look again to update center.
        sc_update = see(r)
        big_box_u = sc_update.get(big_box) or sc_update.find('block', near=p_goal) or sc_update.find('tray', near=p_goal)
        if big_box_u is None:
            return s.fail('perception')
        
        # 2. Push towards side wall.
        curr_center_2 = np.array(big_box_u.center)
        tcp_start_2 = curr_center_2 + (S/2)*n_s
        tcp_end_2 = p_goal + (S/2)*n_s
        
        r.move_line(np.r_[tcp_start_2, z_push], topdown_R(0), T=1.0)
        r.move_line(np.r_[tcp_end_2, z_push], topdown_R(0), T=2.0)
        
        # Final nudge towards the back wall to ensure it's flush.
        r.move_line(np.r_[p_goal + (S/2)*n_b, z_push], topdown_R(0), T=1.0)
        r.move_line(np.r_[p_goal + (S/2)*n_b, z_push], topdown_R(0), T=1.0) # redundant but for stability
        
        r.home()

    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        big_box_f = sc_final.get(big_box) or sc_final.find('block', near=p_goal) or sc_final.find('tray', near=p_goal)
        small_box_f = sc_final.find('block', exclude=(big_box_f if big_box_f else big_box))
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        # Place small box on top of the big box.
        dest = place_on(big_box_f, small_box_f)
        held, why = pick_for(r, small_box_f, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

