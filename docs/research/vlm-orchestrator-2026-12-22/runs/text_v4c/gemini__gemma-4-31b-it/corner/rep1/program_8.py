from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and stack a small box on top.
    The big box is too wide to be picked up and must be pushed.
    """

    # 1. Perception: Identify the big box, small box, and fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Distinguish walls (long, narrow) from boxes (square-ish)
        walls = []
        boxes = []
        for p in all_parts:
            if p.length and p.width:
                ratio = max(p.length, p.width) / min(p.length, p.width)
                if ratio > 3.0:
                    walls.append(p)
                else:
                    boxes.append(p)
            elif p.kind == 'board':
                walls.append(p)
            else:
                boxes.append(p)

        # If we didn't find enough walls, refine by length
        if len(walls) < 2:
            # Sort all parts by length; the two longest are usually the walls
            sorted_by_len = sorted(all_parts, key=lambda p: p.length if p.length else 0, reverse=True)
            walls = sorted_by_len[:2]
            # Boxes are those that are not walls (identity check to avoid numpy array comparison errors)
            boxes = [p for p in all_parts if not any(p is w for w in walls)]

        if len(boxes) < 2:
            return s.fail('perception')

        # Big box is the largest among the square-ish ones, small box is the smallest
        big_box = max(boxes, key=lambda p: p.radius if p.radius else 0)
        small_box = min(boxes, key=lambda p: p.radius if p.radius else 0)

        if big_box is None or small_box is None:
            return s.fail('perception')

    # 2. Determine the target corner and orientation.
    B_back = None
    B_side = None
    # The back wall is roughly square to the arm's reach (normal approx +/- X)
    for b in walls:
        norm = np.array(b.normal) if b.normal else np.array([1.0, 0.0])
        if abs(norm[0]) > abs(norm[1]):
            B_back = b
        else:
            B_side = b

    if B_back is None or B_side is None:
        B_back, B_side = walls[0], walls[1]

    # Calculate intersection P_corner of the two walls
    C1 = np.array(B_back.center)
    A1 = np.array(B_back.axis) if B_back.axis else np.array([0, 1])
    C2 = np.array(B_side.center)
    A2 = np.array(B_side.axis) if B_side.axis else np.array([1, 0])

    denom = A1[0] * A2[1] - A1[1] * A2[0]
    if abs(denom) < 1e-5:
        return s.fail('perception')
    t = ((C2[0] - C1[0]) * A2[1] - (C2[1] - C1[1]) * A2[0]) / denom
    P_corner = C1 + t * A1

    # Inward normals pointing towards the big box's initial position
    C_box = np.array(big_box.center)
    N_back = np.array(B_back.normal) if B_back.normal else np.array([1.0, 0.0])
    N_back_in = N_back if np.dot(C_box - C1, N_back) > 0 else -N_back
    N_side = np.array(B_side.normal) if B_side.normal else np.array([0.0, 1.0])
    N_side_in = N_side if np.dot(C_box - C2, N_side) > 0 else -N_side

    # Target center for the big box when flush in corner
    # big_box.length is used as the square side width W
    W = big_box.length if big_box.length else 0.11
    C_target = P_corner + (W/2) * N_back_in + (W/2) * N_side_in

    # 3. Push the big box into the corner.
    v_push = C_target - C_box
    dist_push = np.linalg.norm(v_push)

    if dist_push > 0.005:
        u_push = v_push / dist_push
        with step(r, 'push_box') as s_push:
            # Use closed gripper as a pusher
            r.open(0.0)

            # Push from behind the box's current center to slightly beyond the target center
            # TCP is the center of the jaws. Offset by W/2 to push the face.
            tcp_start = C_box - (W/2 + 0.02) * u_push
            tcp_end = C_target - (W/2 - 0.01) * u_push
            
            # Jaws square to the push direction (tangent to push vector)
            r_rot = topdown_R(np.arctan2(u_push[1], u_push[0]) + np.pi/2)
            
            # Push height: big box is 3.0-3.8 cm, fence is 2.5-3.0 cm.
            # TCP at 0.02m pushes the center of the box face.
            r.move_line([*tcp_start, 0.02], r_rot, 1.0)
            r.move_line([*tcp_end, 0.02], r_rot, 2.5)
            r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s_stack:
        # Look again to find updated positions
        sc_final = see(r)
        all_final = sc_final.all()
        
        # The big box should now be near C_target
        big_box_final = None
        min_d = 1.0
        for p in all_final:
            d = np.linalg.norm(np.array(p.center) - C_target)
            if d < min_d:
                min_d = d
                big_box_final = p
        
        # Small box is the smallest remaining part
        others = [p for p in all_final if not (p is big_box_final)]
        if not others:
            return s_stack.fail('perception')
        small_box_final = min(others, key=lambda p: p.radius if p.radius else 0)
        
        if big_box_final is None or small_box_final is None:
            return s_stack.fail('perception')
            
        # Plan place on top of the big box
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

