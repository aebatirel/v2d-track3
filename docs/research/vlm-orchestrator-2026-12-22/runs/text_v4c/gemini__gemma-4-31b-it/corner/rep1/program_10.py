from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls,
    and put a small box on top of it.
    The big box is too wide to be picked up and must be pushed.
    """

    # Helper to identify parts by shape
    def is_long(p):
        if not p.length or not p.width: return False
        return max(p.length, p.width) / min(p.length, p.width) > 2.0

    def is_square(p):
        if not p.length or not p.width: return False
        return max(p.length, p.width) / min(p.length, p.width) < 2.0

    # 1. Perception: Identify the big box, small box, and fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Walls are long and narrow; boxes are square-ish.
        # Prefer 'board' kind for walls, but fallback to geometric check.
        walls = sc.all('board')
        if not walls:
            walls = [p for p in all_parts if is_long(p)]
        
        squares = [p for p in all_parts if is_square(p)]
        if not squares:
            # Fallback: if not identified as square, just look for 'block's
            squares = sc.all('block')

        if len(squares) < 2:
            return s.fail('perception')
        
        # Big box is the largest square, small box is the smallest.
        big_box = max(squares, key=lambda p: p.radius if p.radius else 0)
        small_box = min(squares, key=lambda p: p.radius if p.radius else 0)
        
        if big_box is small_box:
            return s.fail('perception')

    # 2. Determine the target corner and orientation.
    W = big_box.length if big_box.length else 0.11
    C_box_start = np.array(big_box.center)
    
    C_target = None
    
    if len(walls) >= 2:
        # Identify back wall (roughly square to arm) and side wall
        # The back wall is the one whose axis is more perpendicular to the base-to-wall vector.
        def wall_score(w):
            vec = np.array(w.center)
            axis = np.array(w.axis)
            return abs(np.dot(vec / (np.linalg.norm(vec) + 1e-6), axis))
        
        sorted_walls = sorted(walls, key=wall_score, reverse=True)
        W_back = sorted_walls[0]
        W_side = sorted_walls[1]
        
        C1, A1 = np.array(W_back.center), np.array(W_back.axis)
        C2, A2 = np.array(W_side.center), np.array(W_side.axis)
        
        # Find intersection P_corner of two lines: C1 + t*A1 and C2 + s*A2
        denom = A1[0] * A2[1] - A1[1] * A2[0]
        if abs(denom) < 1e-5:
            P_corner = C1
        else:
            t = ((C2[0] - C1[0]) * A2[1] - (C2[1] - C1[1]) * A2[0]) / denom
            P_corner = C1 + t * A1
            
        # Determine inward normals (pointing towards the boxes)
        N_back = np.array(W_back.normal) if W_back.normal else np.array([1.0, 0.0])
        N_back_in = N_back if np.dot(C_box_start - C1, N_back) > 0 else -N_back
        
        N_side = np.array(W_side.normal) if W_side.normal else np.array([0.0, 1.0])
        N_side_in = N_side if np.dot(C_box_start - C2, N_side) > 0 else -N_side
        
        C_target = P_corner + (W/2) * N_back_in + (W/2) * N_side_in
    else:
        # Fallback to a likely position if walls are not clearly identified
        # Center is ~21 cm from base, az ~ -10 deg
        C_target = np.array([0.21 * np.cos(np.radians(-10)), 0.21 * np.sin(np.radians(-10))])

    # 3. Push the big box into the corner.
    if C_target is not None:
        v_push = C_target - C_box_start
        dist_push = np.linalg.norm(v_push)

        if dist_push > 0.005:
            u_push = v_push / dist_push
            with step(r, 'push_box') as s_push:
                r.open(0.0) # Close gripper for pushing
                # Push from behind the box center to slightly beyond the target to ensure flush fit
                # Offset by roughly half width + 2cm
                push_offset = (W/2 + 0.02)
                tcp_start = C_box_start - push_offset * u_push
                tcp_end = C_target - (push_offset - 0.01) * u_push
                
                # Jaws perpendicular to push direction
                r_rot = topdown_R(np.arctan2(u_push[1], u_push[0]) + np.pi/2)
                
                # Push at height 2cm (above table, below top of box)
                r.move_line([*tcp_start, 0.02], r_rot, 1.0)
                r.move_line([*tcp_end, 0.02], r_rot, 2.0)
                r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s_stack:
        # Re-scan to find the big box's new position and the small box
        sc_final = see(r)
        all_final = sc_final.all()
        
        # Find boxes again
        squares_final = [p for p in all_final if is_square(p)]
        if not squares_final:
            squares_final = sc_final.all('block')
            
        if len(squares_final) < 2:
            return s_stack.fail('perception')
            
        # Big box is the one nearest the target center
        big_box_final = min(squares_final, key=lambda p: np.linalg.norm(np.array(p.center) - C_target))
        # Small box is the smallest one
        small_box_final = min(squares_final, key=lambda p: p.radius if p.radius else 0)
        
        if big_box_final is small_box_final:
            # If only one box seen or they are the same, try by size
            big_box_final = max(squares_final, key=lambda p: p.radius if p.radius else 0)
            small_box_final = min(squares_final, key=lambda p: p.radius if p.radius else 0)

        # Plan placing small box on top of the big box
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST
