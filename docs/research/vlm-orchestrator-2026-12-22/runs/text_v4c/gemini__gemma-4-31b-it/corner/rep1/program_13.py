from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls,
    and put a small box on top of it.
    """

    # 1. Perception: Identify the big box, small box, and fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Walls are identified as 'board'. If not, look for high-aspect-ratio parts.
        walls = sc.all('board')
        if len(walls) < 2:
            walls = [p for p in all_parts if p.length and p.width and (max(p.length, p.width) / min(p.length, p.width) > 2.0)]
        
        # Boxes are identified as 'block's.
        blocks = sc.all('block')
        if len(blocks) < 2:
            blocks = [p for p in all_parts if p not in walls]

        if len(blocks) < 2:
            return s.fail('perception')
        
        # Big box is the largest block, small box is the smallest.
        big_box = max(blocks, key=lambda p: p.radius if p.radius else 0)
        small_box = min(blocks, key=lambda p: p.radius if p.radius else 0)
        
        if big_box is small_box:
            return s.fail('perception')

    # 2. Determine the target corner and orientation.
    C_box_start = np.array(big_box.center)
    W = big_box.length if big_box.length else 0.11
    
    if len(walls) >= 2:
        # Identify back wall (roughly square to arm reach) and side wall.
        def back_wall_score(w):
            vec = np.array(w.center)
            axis = np.array(w.axis)
            # Wall axis perpendicular to radial vector (dot product near 0).
            return abs(np.dot(vec / (np.linalg.norm(vec) + 1e-6), axis))
        
        sorted_walls = sorted(walls, key=back_wall_score)
        W_back = sorted_walls[0]
        W_side = sorted_walls[1]
        
        C1, A1 = np.array(W_back.center), np.array(W_back.axis)
        C2, A2 = np.array(W_side.center), np.array(W_side.axis)
        
        # Line intersection for the corner: C1 + t*A1 = C2 + s*A2
        denom = A1[0] * A2[1] - A1[1] * A2[0]
        if abs(denom) < 1e-5:
            P_corner = C1
        else:
            t = ((C2[0] - C1[0]) * A2[1] - (C2[1] - C1[1]) * A2[0]) / denom
            P_corner = C1 + t * A1
            
        # Determine inward normals (pointing towards the box)
        def get_inward_normal(wall, target_pt):
            axis = np.array(wall.axis)
            n1 = np.array([-axis[1], axis[0]])
            n2 = -n1
            return n1 if np.dot(target_pt - np.array(wall.center), n1) > 0 else n2
        
        N_back_in = get_inward_normal(W_back, C_box_start)
        N_side_in = get_inward_normal(W_side, C_box_start)
        
        # Corner target center: accounting for wall thickness (1cm -> 0.005 offset from center)
        C_target = P_corner + (W/2 + 0.005) * N_back_in + (W/2 + 0.005) * N_side_in
    else:
        return s.fail('perception')

    # 3. Push the big box into the corner.
    with step(r, 'push_box') as s_push:
        r.open(0.0) # Close gripper to use as a flat pusher face
        
        # Push 1: Flush against the back wall.
        u1 = -N_back_in # Push direction (towards wall)
        offset_dist = (W/2 + 0.02)
        tcp_start1 = C_box_start - offset_dist * u1
        tcp_end1 = C_target - offset_dist * u1 - 0.02 * u1 # push slightly past
        
        # Rotation: gripper pads square to the push direction u1.
        az1 = np.arctan2(u1[1], u1[0])
        rot1 = topdown_R(az1 + np.pi/2)
        
        r.move_line([*tcp_start1, 0.05], rot1, 1.0)
        r.move_line([*tcp_start1, 0.02], rot1, 0.5)
        r.move_line([*tcp_end1, 0.02], rot1, 2.0)
        
        # Push 2: Slide along the back wall until flush against the side wall.
        u2 = -N_side_in # Push direction (towards side wall)
        tcp_start2 = (C_target + 0.05 * N_side_in) - offset_dist * u2
        tcp_end2 = C_target - offset_dist * u2 - 0.02 * u2
        
        az2 = np.arctan2(u2[1], u2[0])
        rot2 = topdown_R(az2 + np.pi/2)
        
        r.move_line([*tcp_start2, 0.02], rot2, 1.0)
        r.move_line([*tcp_end2, 0.02], rot2, 2.0)
        r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s_stack:
        sc_final = see(r)
        # Redetect blocks to get updated positions.
        blocks_final = sc_final.all('block')
        if len(blocks_final) < 2:
            blocks_final = sc_final.all()
            
        if len(blocks_final) < 2:
            return s_stack.fail('perception')
            
        # Identify big box (nearest target) and small box (smallest).
        big_box_final = min(blocks_final, key=lambda p: np.linalg.norm(np.array(p.center) - C_target))
        small_box_final = min(blocks_final, key=lambda p: p.radius if p.radius else 0)
        
        if big_box_final is small_box_final:
            big_box_final = max(blocks_final, key=lambda p: p.radius if p.radius else 0)
            small_box_final = min(blocks_final, key=lambda p: p.radius if p.radius else 0)

        # Place small box on top.
        dest = place_on(big_box_final, small_box_final)
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST
