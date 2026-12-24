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
        all_parts = sc.all()
        
        # Identify the big box (approx 11cm square, 3-4cm tall).
        # It might be seen as a 'tray' if it's low, or a 'block'.
        big_box = None
        # Identify the small box (approx 3cm cube).
        small_box = None
        # Identify the fence walls (seen as 'board's).
        walls = sc.all('board')
        
        for p in all_parts:
            if p.kind == 'board':
                continue
            l, w = p.length, p.width
            if l is None or w is None:
                continue
            if abs(l - w) < 0.02 and l > 0.08:
                big_box = p
            elif l < 0.06:
                small_box = p
        
        if big_box is None or small_box is None or len(walls) < 2:
            return s.fail('perception')
            
        # The back wall runs roughly square to the arm's reach.
        # its normal points roughly towards the arm's base.
        wall_back = None
        wall_side = None
        
        # We distinguish back and side walls by checking their axis relative to the base.
        # Back wall's axis should be nearly perpendicular to the vector from base to wall.
        for w_p in walls:
            vec_to_wall = np.array(w_p.center)
            dot = np.abs(np.dot(vec_to_wall / np.linalg.norm(vec_to_wall), np.array(w_p.axis)))
            if dot < 0.2: # Roughly perpendicular
                wall_back = w_p
                break
        
        if wall_back is None:
            wall_back = walls[0]
        wall_side = walls[1] if wall_back == walls[0] else walls[0]
        
        # Corner calculation: Intersection of the two board centerlines.
        cb, ab = np.array(wall_back.center), np.array(wall_back.axis)
        cs, as_ = np.array(wall_side.center), np.array(wall_side.axis)
        
        mat = np.array([[ab[0], -as_[0]], [ab[1], -as_[1]]])
        rhs = cs - cb
        try:
            sol = np.linalg.solve(mat, rhs)
            c_corner = cb + sol[0] * ab
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Determine the inward normals (pointing into the room).
        # The room is where the big box is.
        n_back = np.array([-ab[1], ab[0]])
        if np.dot(n_back, np.array(big_box.center) - cb) < 0:
            n_back = -n_back
            
        n_side = np.array([-as_[1], as_[0]])
        if np.dot(n_side, np.array(big_box.center) - cs) < 0:
            n_side = -n_side
            
        # The target center for the big box (flush in the corner).
        # Walls are 1cm thick; intersection of centerlines is the center of that thickness.
        # Inner corner is c_corner + 0.005 * n_back + 0.005 * n_side.
        w_box = big_box.width
        c_goal = c_corner + (w_box/2 + 0.005) * n_back + (w_box/2 + 0.005) * n_side
        
        s.note(c_goal=c_goal, n_back=n_back, n_side=n_side)

    # 2. Push big box into corner
    with step(r, 'push_big_box') as s:
        z_push = 0.02  # Middle of the box height (3.0-3.8 cm)
        r.home()
        r.open(0.0)  # Use closed gripper as a pusher
        
        c_box = np.array(big_box.center)
        
        # Push 1: Move box against the back wall (direction -n_back).
        # Position gripper behind the box relative to the back wall.
        push_dist = 0.06
        p_approach1 = c_box + push_dist * n_back
        r.move_line(np.append(p_approach1, z_push + 0.02), topdown_R(np.arctan2(n_back[1], n_back[0])), 1.0)
        r.move_line(np.append(p_approach1, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 0.5)
        
        # Push towards the goal along the back wall's normal.
        p_push1_end = c_goal + push_dist * n_back
        r.move_line(np.append(p_push1_end, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 2.0)
        
        # Push 2: Move box against the side wall (direction -n_side).
        # The box is now roughly at c_goal along n_back.
        # Position gripper to the side of the box.
        p_approach2 = c_goal + push_dist * n_side
        r.move_line(np.append(p_approach2, z_push + 0.02), topdown_R(np.arctan2(n_side[1], n_side[0])), 1.0)
        r.move_line(np.append(p_approach2, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 0.5)
        
        # Push towards the goal along the side wall's normal.
        p_push2_end = c_goal + push_dist * n_side
        # Since it's already at c_goal along n_side (approaching), this is just to ensure flushness.
        # However, the box likely needs to move from its initial side offset.
        # Let's use the initial c_box projection.
        c_box_side_proj = c_box + np.dot(c_goal - c_box, n_back) * n_back
        p_start2 = c_box_side_proj + push_dist * n_side
        
        # Re-approach and push
        r.move_line(np.append(p_start2, z_push + 0.02), topdown_R(np.arctan2(n_side[1], n_side[0])), 1.0)
        r.move_line(np.append(p_start2, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 0.5)
        r.move_line(np.append(p_push2_end, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 2.0)
        
        r.home()

    # 3. Stack small box
    with step(r, 'stack_small_box') as s:
        # Re-scan to find updated positions.
        sc_final = see(r)
        # Big box is now in the corner.
        trays = sc_final.all('tray') + sc_final.all('block')
        if not trays:
            return s.fail('perception')
        # The big box is the largest square-ish object.
        big_box_final = max(trays, key=lambda p: p.length if p.length else 0)
        small_box_final = sc_final.find('block', exclude=(big_box_final,))
        
        if small_box_final is None:
            # Try finding any block if exclusion failed.
            small_box_final = sc_final.find('block')
            if small_box_final == big_box_final:
                return s.fail('perception')
        
        if small_box_final is None:
            return s.fail('perception')
            
        # Place the small box on top of the big box.
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST

