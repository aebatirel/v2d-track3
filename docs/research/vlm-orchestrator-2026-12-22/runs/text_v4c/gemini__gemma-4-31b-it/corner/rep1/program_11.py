from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls,
    and put a small box on top of it.
    The big box is too wide to be picked up and must be pushed.
    """

    # 1. Perception: Identify the big box, small box, and fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Walls are typically identified as 'board'.
        walls = sc.all('board')
        if len(walls) < 2:
            # Fallback: find parts that are long and thin.
            walls = [p for p in all_parts if p.length and p.width and (max(p.length, p.width) / min(p.length, p.width) > 2.0)]
        
        # Boxes are 'block's. 
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Fallback: any part that is not a wall.
            blocks = [p for p in all_parts if p not in walls]

        if len(blocks) < 2:
            return s.fail('perception')
        
        # Big box is the largest block, small box is the smallest.
        big_box = max(blocks, key=lambda p: p.radius if p.radius else 0)
        small_box = min(blocks, key=lambda p: p.radius if p.radius else 0)
        
        if big_box is small_box:
            return s.fail('perception')

    # 2. Determine the target corner.
    C_box_start = np.array(big_box.center)
    W = big_box.length if big_box.length else 0.11
    
    if len(walls) >= 2:
        # The back wall is roughly square to the arm's reach.
        # Its axis is roughly perpendicular to the vector from base to wall.
        def back_wall_score(w):
            vec = np.array(w.center)
            axis = np.array(w.axis)
            return abs(np.dot(vec / (np.linalg.norm(vec) + 1e-6), axis))
        
        sorted_walls = sorted(walls, key=back_wall_score)
        W_back = sorted_walls[0] # Lowest dot product -> most perpendicular axis
        W_side = sorted_walls[1]
        
        C1, A1 = np.array(W_back.center), np.array(W_back.axis)
        C2, A2 = np.array(W_side.center), np.array(W_side.axis)
        
        # Intersection of lines C1 + t*A1 and C2 + s*A2
        denom = A1[0] * A2[1] - A1[1] * A2[0]
        if abs(denom) < 1e-5:
            P_corner = C1
        else:
            t = ((C2[0] - C1[0]) * A2[1] - (C2[1] - C1[1]) * A2[0]) / denom
            P_corner = C1 + t * A1
            
        # Determine inward normals (pointing towards the box)
        N_back = np.array(W_back.normal) if W_back.normal else np.array([1.0, 0.0])
        N_back_in = N_back if np.dot(C_box_start - C1, N_back) > 0 else -N_back
        
        N_side = np.array(W_side.normal) if W_side.normal else np.array([0.0, 1.0])
        N_side_in = N_side if np.dot(C_box_start - C2, N_side) > 0 else -N_side
        
        C_target = P_corner + (W/2) * N_back_in + (W/2) * N_side_in
    else:
        # Extremely rare fallback based on task description
        C_target = np.array([0.21 * np.cos(np.radians(-10)), 0.21 * np.sin(np.radians(-10))])

    # 3. Push the big box into the corner.
    with step(r, 'push_box') as s_push:
        v_push = C_target - C_box_start
        dist_push = np.linalg.norm(v_push)

        if dist_push > 0.005:
            u_push = v_push / dist_push
            # Use the jaw to push. Close the gripper for stability.
            r.open(0.0)
            
            # Position TCP behind the box
            push_offset = (W/2 + 0.02)
            tcp_start = C_box_start - push_offset * u_push
            tcp_end = C_target - (push_offset - 0.01) * u_push
            
            # Gripper axis perpendicular to push direction
            r_rot = topdown_R(np.arctan2(u_push[1], u_push[0]) + np.pi/2)
            
            # Approach and push at mid-height (~2cm)
            r.move_line([*tcp_start, 0.05], r_rot, 1.0) # Approach high
            r.move_line([*tcp_start, 0.02], r_rot, 0.5) # Lower to push height
            r.move_line([*tcp_end, 0.02], r_rot, 2.0)   # Push
            r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s_stack:
        # Re-scan to update positions
        sc_final = see(r)
        blocks_final = sc_final.all('block')
        if len(blocks_final) < 2:
            # Fallback to any part for the big box if only small one is block
            blocks_final = sc_final.all()
            
        if len(blocks_final) < 2:
            return s_stack.fail('perception')
            
        # Big box is the one nearest the target; small box is the smallest.
        big_box_final = min(blocks_final, key=lambda p: np.linalg.norm(np.array(p.center) - C_target))
        small_box_final = min(blocks_final, key=lambda p: p.radius if p.radius else 0)
        
        if big_box_final is small_box_final:
             # Just in case they are identical in size, distinguish by position
             big_box_final = max(blocks_final, key=lambda p: p.radius if p.radius else 0)
             small_box_final = min(blocks_final, key=lambda p: p.radius if p.radius else 0)

        # Use library to place the small box on the big box
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST
