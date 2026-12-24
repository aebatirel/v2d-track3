from lib4 import *
import numpy as np

def run(r, sk, **options):
    # 1. Perception: Identify big box, small box, and the L-shaped fence.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        
        big_box = None
        small_box = None
        fence_parts = []
        
        for p in all_parts:
            # Big box: square-ish and approx 11cm.
            if p.length is not None and p.width is not None:
                if 0.10 <= p.length <= 0.13 and 0.10 <= p.width <= 0.13:
                    big_box = p
                # Small box: cube approx 3cm.
                elif 0.025 <= p.length <= 0.04 and 0.025 <= p.width <= 0.04:
                    small_box = p
                # Fence walls: long and thin.
                elif p.length > 0.10 and p.width < 0.03:
                    fence_parts.append(p)
        
        # Fallback: if not clearly identified, try to use kinds.
        if big_box is None:
            trays = sc.all('tray')
            for t in trays:
                if t.length is not None and t.width is not None and 0.10 <= t.length <= 0.13:
                    big_box = t
                    break
        
        if small_box is None:
            small_box = sc.find('block')
            
        if big_box is None or small_box is None or not fence_parts:
            return s.fail('perception')

    # 2. Corner Geometry Analysis
    # Back wall: roughly square to arm's reach (axis perp to center).
    # Side wall: roughly parallel to arm's reach (axis parallel to center).
    back_wall = None
    side_wall = None
    
    for p in fence_parts:
        C = np.array(p.center)
        A = np.array(p.axis)
        # The ratio of dot(A, C) to product of norms is 0 if A is perp to C.
        norm_prod = np.linalg.norm(A) * np.linalg.norm(C)
        if norm_prod > 0 and abs(np.dot(A, C) / norm_prod) < 0.2:
            back_wall = p
        elif norm_prod > 0 and abs(np.dot(A, C) / norm_prod) > 0.7:
            side_wall = p
            
    if back_wall is None or side_wall is None:
        # Heuristic if logic above fails: pick by length or position.
        if len(fence_parts) >= 2:
            back_wall = fence_parts[0]
            side_wall = fence_parts[1]
        else:
            return s.fail('perception')

    C_back = np.array(back_wall.center)
    A_back = np.array(back_wall.axis)
    C_side = np.array(side_wall.center)
    A_side = np.array(side_wall.axis)
    C_box = np.array(big_box.center)
    
    # Normals pointing from walls to the box.
    def get_box_normal(wall):
        # For boards, the normal is a feature. Otherwise, we calculate it from center.
        if wall.normal is not None:
            n = np.array(wall.normal)
            return n if np.dot(n, C_box - np.array(wall.center)) > 0 else -n
        else:
            # Fallback: use the axis. Normal is perp to axis.
            n = np.array([-A_back[1], A_back[0]]) if wall == back_wall else np.array([-A_side[1], A_side[0]])
            return n if np.dot(n, C_box - np.array(wall.center)) > 0 else -n

    n_back = get_box_normal(back_wall)
    n_side = get_box_normal(side_wall)
    
    # The corner is the intersection of the two wall lines.
    # Line 1: C_back + t*A_back, Line 2: C_side + u*A_side.
    # C_back + t*A_back = C_side + u*A_side
    # t*A_back - u*A_side = C_side - C_back
    M = np.array([A_back, -A_side]).T
    rhs = C_side - C_back
    try:
        res = np.linalg.solve(M, rhs)
        t_corner = res[0]
        C_corner = C_back + t_corner * A_back
    except np.linalg.LinAlgError:
        C_corner = (C_back + C_side) / 2
        
    W = big_box.radius * 2
    C_target = C_corner + (W/2) * n_back + (W/2) * n_side

    # 3. Pushing Strategy
    # Step 1: Push the big box flush against the back wall.
    with step(r, 'push_back') as s:
        # Push from the side opposite the back wall.
        push_start = C_box + (W/2) * n_back
        # Target is the center of the box when flush against back wall.
        # We push past the target slightly to ensure contact.
        push_end = C_target + (W/2) * n_back - 0.05 * n_back
        
        r_rot = topdown_R(0)
        r.move_line([*push_start, 0.02], r_rot, 1.0)
        r.move_line([*push_end, 0.02], r_rot, 2.0)
        r.home()

    # Update box position for the second push.
    with step(r, 'mid_perception') as s:
        sc = see(r)
        big_box = sc.find('tray', near=C_target, within=0.2) or sc.find('block', near=C_target, within=0.2)
        if big_box is None:
            return s.fail('perception')
        C_box_mid = np.array(big_box.center)

    # Step 2: Push the big box flush against the side wall.
    with step(r, 'push_side') as s:
        push_start = C_box_mid + (W/2) * n_side
        push_end = C_target + (W/2) * n_side - 0.05 * n_side
        
        r_rot = topdown_R(0)
        r.move_line([*push_start, 0.02], r_rot, 1.0)
        r.move_line([*push_end, 0.02], r_rot, 2.0)
        r.home()

    # 4. Placing the Small Box
    with step(r, 'stack_small') as s:
        # Recalibrate positions after pushing.
        sc = see(r)
        big_box = sc.find('tray', near=C_target, within=0.2) or sc.find('block', near=C_target, within=0.2)
        small_box = sc.find('block')
        if big_box is None or small_box is None:
            return s.fail('perception')
            
        dest = place_on(big_box, small_box)
        held, why = pick_for(r, small_box, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

