from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        
        # Identify big box, small box, and fence walls
        # Big box: Square (~11cm x 11cm)
        big_box = None
        # Small box: Small cube (~3cm x 3cm)
        small_box = None
        # Fence: Long and thin parts
        fence_parts = []
        
        for p in all_parts:
            l, w = p.length, p.width
            if l is None or w is None: continue
            
            if abs(l - w) < 0.02 and l > 0.08:
                big_box = p
            elif l < 0.05:
                small_box = p
            elif abs(l - w) > 0.05 and l > 0.10:
                fence_parts.append(p)
                
        if big_box is None or small_box is None or len(fence_parts) < 2:
            return s.fail('perception')
            
        # Identify back wall (further from base) and side wall
        wall_back = max(fence_parts, key=lambda p: np.linalg.norm(p.center))
        wall_side = min(fence_parts, key=lambda p: np.linalg.norm(p.center))
        
        # Calculate corner of the L-fence
        # Line intersection: C_back + t*A_B = C_side + s*A_S
        cb, ab = np.array(wall_back.center), np.array(wall_back.axis)
        cs, as_ = np.array(wall_side.center), np.array(wall_side.axis)
        
        # Solve for t: t*ab - s*as_ = cs - cb
        # [abx -asx] [t] = [csx - cbx]
        # [aby -asy] [s] = [csy - cby]
        mat = np.array([[ab[0], -as_[0]], [ab[1], -as_[1]]])
        rhs = cs - cb
        try:
            sol = np.linalg.solve(mat, rhs)
            t = sol[0]
            c_corner = cb + t * ab
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Determine normals pointing into the room
        # Normal to back wall: perp to ab, points roughly towards base
        n_back = np.array([-ab[1], ab[0]])
        if np.dot(n_back, -cb) < 0:
            n_back = -n_back
            
        # Normal to side wall: perp to as_, points towards big box
        n_side = np.array([-as_[1], as_[0]])
        c_box_init = np.array(big_box.center)
        if np.dot(n_side, c_box_init - cs) < 0:
            n_side = -n_side
            
        # Target center for big box (flush in corner)
        # Walls are 1cm thick, inner corner is offset by 0.005*n_back + 0.005*n_side
        w = big_box.width
        c_goal = c_corner + (w/2 + 0.005) * n_back + (w/2 + 0.005) * n_side
        
        s.note(c_goal=c_goal, n_back=n_back, n_side=n_side)

    # 2. Push big box into corner
    with step(r, 'push_big_box') as s:
        z_push = 0.02 # Mid-height of the box (3-3.8cm)
        r.home()
        r.open(0.0) # Use closed gripper as pusher
        
        # Current position of the box
        c_box = np.array(big_box.center)
        
        # Push 1: Push the box against the back wall
        # Position gripper behind the box relative to n_back
        p_approach = c_box + 0.07 * n_back
        r.move_line(np.append(p_approach, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 1.0)
        
        # Push to goal along n_back direction
        p_push1_end = c_goal + 0.07 * n_back
        r.move_line(np.append(p_push1_end, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 2.0)
        
        # Push 2: Push the box against the side wall (along the back wall)
        # Recalculate current box center (roughly c_goal now in n_back direction)
        c_box_now = c_goal - (np.dot(c_goal - c_box, n_side)) * n_side 
        
        # Position gripper to the side of the box
        p_approach2 = c_box_now + 0.07 * n_side
        r.move_line(np.append(p_approach2, z_push + 0.01), topdown_R(np.arctan2(n_side[1], n_side[0])), 1.0)
        r.move_line(np.append(p_approach2, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 0.5)
        
        # Push to goal along n_side direction
        p_push2_end = c_goal + 0.07 * n_side
        r.move_line(np.append(p_push2_end, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 2.0)
        
        r.home()

    # 3. Stack small box
    with step(r, 'stack_small_box') as s:
        # Look again to find the big box's final position
        sc_final = see(r)
        # Identify big box again (most square tray/block)
        trays_final = sc_final.all('tray') + sc_final.all('block')
        if not trays_final:
            return s.fail('perception')
        
        big_box_final = max(trays_final, key=lambda p: 1.0 / (abs(p.length - p.width) + 0.01))
        small_box_final = sc_final.find('block')
        
        if small_box_final is None:
            return s.fail('perception')
            
        # Place the small box on top of the big box
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
