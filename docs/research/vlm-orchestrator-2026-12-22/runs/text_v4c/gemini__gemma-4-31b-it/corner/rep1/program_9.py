from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and stack a small box on top.
    The big box is too wide to be picked up and must be pushed.
    """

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
        walls = [p for p in all_parts if is_long(p)]
        squares = [p for p in all_parts if is_square(p)]

        if not squares:
            return s.fail('perception')
        
        # Big box is the largest square, small box is the smallest.
        big_box = max(squares, key=lambda p: p.radius if p.radius else 0)
        small_box = min(squares, key=lambda p: p.radius if p.radius else 0)
        
        if big_box is small_box:
            return s.fail('perception')

    # 2. Determine the target corner and orientation.
    # Big box dimensions
    W = big_box.length if big_box.length else 0.11
    C_box = np.array(big_box.center)
    
    if len(walls) >= 2:
        # Use the two longest parts as walls
        sorted_walls = sorted(walls, key=lambda p: p.length if p.length else 0, reverse=True)
        W_back = sorted_walls[0]
        W_side = sorted_walls[1]
        
        C1, A1 = np.array(W_back.center), np.array(W_back.axis)
        C2, A2 = np.array(W_side.center), np.array(W_side.axis)
        
        denom = A1[0] * A2[1] - A1[1] * A2[0]
        if abs(denom) < 1e-5:
            P_corner = C1 # fallback
        else:
            t = ((C2[0] - C1[0]) * A2[1] - (C2[1] - C1[1]) * A2[0]) / denom
            P_corner = C1 + t * A1
            
        N_back = np.array(W_back.normal) if W_back.normal else np.array([1.0, 0.0])
        N_back_in = N_back if np.dot(C_box - C1, N_back) > 0 else -N_back
        N_side = np.array(W_side.normal) if W_side.normal else np.array([0.0, 1.0])
        N_side_in = N_side if np.dot(C_box - C2, N_side) > 0 else -N_side
        
    elif len(walls) == 1:
        # Only one wall seen (likely the back wall). Infer the corner.
        W_back = walls[0]
        C1, A1 = np.array(W_back.center), np.array(W_back.axis)
        
        # Corner is one of the ends of the back wall closest to the big box.
        end1 = C1 + (W_back.length / 2) * A1
        end2 = C1 - (W_back.length / 2) * A1
        P_corner = end1 if np.linalg.norm(end1 - C_box) < np.linalg.norm(end2 - C_box) else end2
        
        N_back = np.array(W_back.normal) if W_back.normal else np.array([1.0, 0.0])
        N_back_in = N_back if np.dot(C_box - C1, N_back) > 0 else -N_back
        
        # Side wall is perpendicular to back wall. Its normal N_side_in points towards the box.
        # N_side_in must be perpendicular to N_back_in.
        perp_n = np.array([-N_back_in[1], N_back_in[0]])
        N_side_in = perp_n if np.dot(C_box - P_corner, perp_n) > 0 else -perp_n
    else:
        # No walls detected; use a guess based on task description
        # target: r=0.21, az=-10 deg
        C_target = np.array([0.21 * np.cos(np.radians(-10)), 0.21 * np.sin(np.radians(-10))])
        P_corner = C_target - 0.055 * np.array([1.0, 0.0]) # dummy
        # We skip pushing if we can't find walls, but we might still try.
    
    if 'C_target' not in locals():
        C_target = P_corner + (W/2) * N_back_in + (W/2) * N_side_in

    # 3. Push the big box into the corner.
    v_push = C_target - C_box
    dist_push = np.linalg.norm(v_push)

    if dist_push > 0.005:
        u_push = v_push / dist_push
        with step(r, 'push_box') as s_push:
            r.open(0.0)
            # Push from slightly behind the box center to the target
            tcp_start = C_box - (W/2 + 0.02) * u_push
            tcp_end = C_target - (W/2 - 0.01) * u_push
            
            # Align jaws perpendicular to push direction
            r_rot = topdown_R(np.arctan2(u_push[1], u_push[0]) + np.pi/2)
            
            # Push height: 2cm is typically below the top and above the table
            r.move_line([*tcp_start, 0.02], r_rot, 1.0)
            r.move_line([*tcp_end, 0.02], r_rot, 2.0)
            r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s_stack:
        # Re-scan to find final position of big box
        sc_final = see(r)
        all_final = sc_final.all()
        
        # Big box is now the largest square-ish part near C_target
        squares_final = [p for p in all_final if is_square(p)]
        if not squares_final:
            return s_stack.fail('perception')
            
        big_box_final = min(squares_final, key=lambda p: np.linalg.norm(np.array(p.center) - C_target))
        
        # Small box is the smallest square-ish part
        small_box_final = min(squares_final, key=lambda p: p.radius if p.radius else 0)
        
        if big_box_final is small_box_final:
            return s_stack.fail('perception')
            
        # Plan placing small box on top of the big box
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

