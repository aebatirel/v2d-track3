from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too large to be picked up, so it must be pushed.
    """
    
    # 1. Perception: Identify the big box, small box, and the fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Fence walls are 'board's.
        walls = sc.all('board')
        if len(walls) < 2:
            return s.fail('perception')
        
        # Identify the big box (approx 11cm square).
        # It might be seen as a 'tray' or a 'block'.
        big_box = None
        small_box = None
        
        # Search for boxes among all parts.
        for p in sc.all():
            if p.kind == 'board':
                continue
            l, w = p.length, p.width
            if l is None or w is None:
                continue
            if l > 0.08:
                big_box = p
            elif l < 0.06:
                small_box = p
        
        if big_box is None or small_box is None:
            return s.fail('perception')
            
        # Determine back wall vs side wall.
        # Back wall's axis is roughly perpendicular to the vector from base to wall.
        wall_back = None
        for w_p in walls:
            vec_to_wall = np.array(w_p.center)
            norm_vec = vec_to_wall / np.linalg.norm(vec_to_wall)
            dot = np.abs(np.dot(norm_vec, np.array(w_p.axis)))
            if dot < 0.2: # Roughly perpendicular
                wall_back = w_p
                break
        
        if wall_back is None:
            wall_back = walls[0]
        wall_side = walls[1] if wall_back == walls[0] else walls[0]
        
        # Corner calculation: Intersection of the two wall centerlines.
        cb, ab = np.array(wall_back.center), np.array(wall_back.axis)
        cs, as_ = np.array(wall_side.center), np.array(wall_side.axis)
        
        # Solve cb + t*ab = cs + u*as
        mat = np.array([[ab[0], -as_[0]], [ab[1], -as_[1]]])
        rhs = cs - cb
        try:
            sol = np.linalg.solve(mat, rhs)
            c_corner = cb + sol[0] * ab
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Determine inward normals (pointing into the room, where the big box is).
        # n_back is perpendicular to ab.
        n_back_candidate = np.array([-ab[1], ab[0]])
        n_back = n_back_candidate if np.dot(n_back_candidate, np.array(big_box.center) - cb) > 0 else -n_back_candidate
            
        # n_side is perpendicular to as_.
        n_side_candidate = np.array([-as_[1], as_[0]])
        n_side = n_side_candidate if np.dot(n_side_candidate, np.array(big_box.center) - cs) > 0 else -n_side_candidate
            
        # The target center for the big box (flush in the corner).
        # Walls are 1cm thick. Inner corner = c_corner + 0.005*n_back + 0.005*n_side.
        # Goal center = inner_corner + (w_box/2)*n_back + (w_box/2)*n_side.
        w_box = big_box.width
        c_goal = c_corner + (w_box/2 + 0.005) * n_back + (w_box/2 + 0.005) * n_side
        
        s.note(c_goal=c_goal, n_back=n_back, n_side=n_side)

    # 2. Push big box into corner
    with step(r, 'push_big_box') as s:
        z_push = 0.02  # Mid-height of the big box
        r.home()
        r.open(0.0)  # Close gripper to use as a pusher
        
        c_box = np.array(big_box.center)
        push_offset = w_box/2 + 0.03 # Gripper position relative to box center
        
        # Push 1: Align against the back wall.
        # Position gripper behind the box relative to the back wall.
        p_start1 = c_box + push_offset * n_back
        # To avoid colliding with the box during approach, we lift slightly.
        r.move_line(np.append(p_start1, z_push + 0.03), topdown_R(np.arctan2(n_back[1], n_back[0])), 1.0)
        r.move_line(np.append(p_start1, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 0.5)
        
        # Push the box towards the back wall until it's flush.
        p_end1 = c_goal + push_offset * n_back
        r.move_line(np.append(p_end1, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 2.0)
        
        # Push 2: Align against the side wall.
        # Current estimated center is now roughly at the back wall's target depth.
        # Position gripper behind the box relative to the side wall.
        p_start2 = c_goal + push_offset * n_side
        # Re-approach from a safer distance to avoid the box if it's not perfectly at c_goal yet.
        # Use the initial projection to find where it is roughly.
        c_box_proj = c_box + np.dot(c_goal - c_box, n_back) * n_back
        p_start2_safe = c_box_proj + push_offset * n_side
        
        r.move_line(np.append(p_start2_safe, z_push + 0.03), topdown_R(np.arctan2(n_side[1], n_side[0])), 1.0)
        r.move_line(np.append(p_start2_safe, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 0.5)
        
        # Push the box towards the side wall until it's flush.
        p_end2 = c_goal + push_offset * n_side
        r.move_line(np.append(p_end2, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 2.0)
        
        r.home()

    # 3. Stack small box
    with step(r, 'stack_small_box') as s:
        # Re-scan to find the actual current position of the boxes.
        sc_final = see(r)
        # The big box is now the largest square-ish object.
        all_candidates = sc_final.all('tray') + sc_final.all('block')
        if not all_candidates:
            return s.fail('perception')
        big_box_final = max(all_candidates, key=lambda p: p.length if p.length else 0)
        
        small_box_final = sc_final.find('block', exclude=(big_box_final,))
        if small_box_final is None:
            # Fallback search.
            small_box_final = sc_final.find('block')
            if small_box_final == big_box_final:
                return s.fail('perception')
        
        if small_box_final is None:
            return s.fail('perception')
            
        # Place the small box on top of the big box.
        # place_on centers the small box on the big box's center.
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None
