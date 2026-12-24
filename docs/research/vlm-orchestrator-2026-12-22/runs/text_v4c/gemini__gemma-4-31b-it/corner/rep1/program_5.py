from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and stack a small box on top.
    The big box is too wide to be picked up and must be pushed.
    """

    # 1. Perception: Identify the big box, small box, and fence.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
            
        # Sort parts by size to help distinguish
        sorted_parts = sorted(all_parts, key=lambda p: p.radius if p.radius else 0, reverse=True)
        
        # The big box is roughly square and large (~11cm).
        big_box = None
        for p in sorted_parts:
            if p.length and p.width and abs(p.length - p.width) < 0.02:
                # To avoid picking the small box as big_box
                if p.radius > 0.04: 
                    big_box = p
                    break
        
        # The small box is the smallest part.
        small_box = sorted_parts[-1]
        
        # The fence is everything else.
        fence_parts = [p for p in all_parts if p != big_box and p != small_box]
        
        if big_box is None or small_box is None or not fence_parts:
            return s.fail('perception')

    # 2. Determine the target corner of the fence.
    # The fence consists of a back wall (roughly square to arm reach) and a side wall.
    all_fence_pts = []
    for p in fence_parts:
        all_fence_pts.extend(p.P)
    
    pts = np.array(all_fence_pts)
    x_min, x_max = np.min(pts[:, 0]), np.max(pts[:, 0])
    y_min, y_max = np.min(pts[:, 1]), np.max(pts[:, 1])
    
    # Back wall is at x_max. Side wall is at either y_min or y_max.
    # We find which boundary has more points to identify the side wall.
    y_pts = pts[:, 1]
    count_min = np.sum(np.abs(y_pts - y_min) < 0.01)
    count_max = np.sum(np.abs(y_pts - y_max) < 0.01)
    
    W = big_box.radius * 2  # Approx 0.11m
    if count_min > count_max:
        side_y = y_min
        y_offset = W / 2
    else:
        side_y = y_max
        y_offset = -W / 2
        
    # Target center for the big box when flush in the corner.
    C_target = np.array([x_max - W/2, side_y + y_offset])

    # 3. Push the big box into the corner.
    C_box = np.array(big_box.center)
    v_push = C_target - C_box
    dist = np.linalg.norm(v_push)
    
    if dist > 0.005:
        u_push = v_push / dist
        
        with step(r, 'push_box') as s_push:
            # To push the box effectively, we start behind the box 
            # and push slightly beyond the target center to ensure it's flush.
            # TCP is the point of contact on the box face.
            tcp_start = C_box - (W/2 + 0.02) * u_push
            tcp_end = C_target - (W/2 - 0.03) * u_push
            
            # Rotation for the gripper: perpendicular to the push direction.
            r_rot = topdown_R(np.arctan2(u_push[1], u_push[0]) + np.pi/2)
            
            # Approach
            r.move_line([*tcp_start, 0.02], r_rot, 1.0)
            # Push
            r.move_line([*tcp_end, 0.02], r_rot, 2.0)
            r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s_stack:
        # Update perception to find the big box's final position.
        sc_final = see(r)
        
        # Find the big box again (the one closest to our target).
        big_box_final = None
        for p in sc_final.all():
            if p != small_box:
                dist_to_target = np.linalg.norm(np.array(p.center) - C_target)
                if dist_to_target < 0.1:
                    big_box_final = p
                    break
        
        if big_box_final is None:
            # Fallback to the largest remaining part
            remaining = [p for p in sc_final.all() if p != small_box]
            if remaining:
                big_box_final = max(remaining, key=lambda p: p.radius if p.radius else 0)
            else:
                return s_stack.fail('perception')
        
        small_box_final = sc_final.find('block')
        if small_box_final is None:
            # If not seen as block, take the smallest part
            small_box_final = sorted(sc_final.all(), key=lambda p: p.radius if p.radius else 0)[-1]
        
        # Define placement on top of the big box.
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST
