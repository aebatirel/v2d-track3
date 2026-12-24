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
        # Identify walls as 'board' or fallback to high-aspect-ratio parts.
        walls = sc.all('board')
        if len(walls) < 2:
            all_parts = sc.all()
            walls = [p for p in all_parts if p.length and p.width and (max(p.length, p.width) / min(p.length, p.width) > 2.0)]
        
        # Boxes are typically identified as 'block'.
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Fallback: find any remaining parts that are not walls.
            all_parts = sc.all()
            blocks = [p for p in all_parts if p not in walls]

        if len(blocks) < 2:
            return s.fail('perception')
        
        # Big box is the largest block, small box is the smallest.
        big_box = max(blocks, key=lambda p: p.radius if p.radius else 0)
        small_box = min(blocks, key=lambda p: p.radius if p.radius else 0)
        
        if big_box is small_box:
            return s.fail('perception')
        
        if len(walls) < 2:
            return s.fail('perception')

    # 2. Determine the target corner and orientation.
    # Big box dimensions (square).
    W = big_box.length if big_box.length else 0.11
    C_box_start = np.array(big_box.center)
    
    # Identify back wall (roughly square to arm reach) and side wall.
    # The back wall axis is roughly perpendicular to the radial vector from the base.
    def back_wall_score(w):
        vec = np.array(w.center)
        axis = np.array(w.axis)
        return abs(np.dot(vec / (np.linalg.norm(vec) + 1e-6), axis))
    
    sorted_walls = sorted(walls, key=back_wall_score)
    W_back = sorted_walls[0]
    W_side = sorted_walls[1]
    
    C1, A1 = np.array(W_back.center), np.array(W_back.axis)
    C2, A2 = np.array(W_side.center), np.array(W_side.axis)
    
    # Find intersection of walls: C1 + t*A1 = C2 + s*A2
    denom = A1[0] * A2[1] - A1[1] * A2[0]
    if abs(denom) < 1e-5:
        P_corner = C1
    else:
        t = ((C2[0] - C1[0]) * A2[1] - (C2[1] - C1[1]) * A2[0]) / denom
        P_corner = C1 + t * A1
        
    # Determine inward normals (pointing towards the box)
    def get_inward_normal(wall, target_pt):
        axis = np.array(wall.axis)
        n_candidate = np.array([-axis[1], axis[0]])
        # Check if candidate normal points toward the target point
        if np.dot(target_pt - np.array(wall.center), n_candidate) < 0:
            n_candidate = -n_candidate
        return n_candidate
    
    N_back = get_inward_normal(W_back, C_box_start)
    N_side = get_inward_normal(W_side, C_box_start)
    
    # Corner target center: distance from wall center is (W/2 + wall_thickness/2).
    # Wall thickness is 1cm (0.01m).
    C_target = P_corner + (W/2 + 0.005) * N_back + (W/2 + 0.005) * N_side

    # 3. Push the big box into the corner.
    with step(r, 'push_box') as s_push:
        # Use closed gripper as a flat pusher.
        r.open(0.0) 
        
        # Push 1: Push the box flush against the back wall.
        u_push1 = N_back
        # Positioning the TCP behind the box center along the push direction.
        push_offset = W/2 + 0.02
        tcp_start1 = C_box_start - push_offset * u_push1
        tcp_end1 = C_target - push_offset * u_push1 - 0.01 * u_push1 # slight over-push
        
        # Gripper orientation: pads square to the push direction.
        az1 = np.arctan2(u_push1[1], u_push1[0])
        rot1 = topdown_R(az1 + np.pi/2)
        
        r.move_line([*tcp_start1, 0.05], rot1, 1.0)
        r.move_line([*tcp_start1, 0.02], rot1, 0.5)
        r.move_line([*tcp_end1, 0.02], rot1, 2.0)
        
        # Push 2: Slide the box along the back wall until flush against the side wall.
        u_push2 = N_side
        tcp_start2 = C_box_start - (C_box_start - C_target) - push_offset * u_push2 # simplified
        # More robust: start from the box's current estimated position.
        # Since we just pushed it to the back wall, its center is now approx:
        C_current = C_box_start + (C_target[0] - C_box_start[0]) * N_back[0] # simplified
        # Let's just use the distance from current to target.
        tcp_start2 = C_box_start - push_offset * u_push2
        # We should be careful to only move the box sideways.
        # a more precise start:
        tcp_start2 = (C_box_start + (C_target - C_box_start) * 0) - push_offset * u_push2 # relative
        # Re-calculate: we are at the back wall, now move to side wall.
        tcp_start2 = C_box_start - push_offset * u_push2 
        # Wait, simply: push towards the corner from current location.
        tcp_end2 = C_target - push_offset * u_push2 - 0.01 * u_push2
        
        az2 = np.arctan2(u_push2[1], u_push2[0])
        rot2 = topdown_R(az2 + np.pi/2)
        
        r.move_line([*tcp_start2, 0.05], rot2, 1.0)
        r.move_line([*tcp_start2, 0.02], rot2, 0.5)
        r.move_line([*tcp_end2, 0.02], rot2, 2.0)
        
        r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s_stack:
        # Look again to find updated positions.
        sc_final = see(r)
        blocks_final = sc_final.all('block')
        if len(blocks_final) < 2:
            blocks_final = sc_final.all()
            
        if len(blocks_final) < 2:
            return s_stack.fail('perception')
            
        # Re-identify boxes based on size.
        big_box_final = max(blocks_final, key=lambda p: p.radius if p.radius else 0)
        small_box_final = min(blocks_final, key=lambda p: p.radius if p.radius else 0)
        
        if big_box_final is small_box_final:
            return s_stack.fail('perception')

        # Plan placing the small box on top of the big box.
        dest = place_on(big_box_final, small_box_final)
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None
