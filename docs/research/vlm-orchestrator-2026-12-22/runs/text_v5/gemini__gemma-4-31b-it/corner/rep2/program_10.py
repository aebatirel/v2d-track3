from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and put a small box on top.
    The big box is too wide to grasp, so it must be pushed.
    """

    # 1. Perception: Identify boxes and fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Identify parts by dimensions
        # Small box: smallest part, ~3-4 cm
        box_small = min(all_parts, key=lambda p: p.length)
        
        # Big box: ~11-12 cm square. May be seen as 'block' or 'tray'.
        box_big = None
        for p in all_parts:
            if 0.10 < p.length < 0.14 and 0.08 < p.width < 0.14:
                box_big = p
                break
        if box_big is None:
            return s.fail('perception')

        # Walls: Long and thin.
        walls = []
        for p in all_parts:
            if p != box_big and p != box_small and p.length > 0.10 and p.width < 0.05:
                walls.append(p)
        
        # If the walls are not seen as 'boards' (thin blocks), 
        # they might be seen as 'trays' if the camera sees the top.
        if len(walls) < 2:
            for p in all_parts:
                if p != box_big and p != box_small and p.kind == 'tray' and p.width < 0.06:
                    walls.append(p)
        
        # We need both walls to find the corner intersection.
        if len(walls) < 2:
            # Fallback: if only one wall is found, we might have to guess or fail.
            # But given the scene, we should expect two.
            return s.fail('perception')

        s.note(msg=f"Big box: {box_big.center}, Small box: {box_small.center}, Walls: {len(walls)}")

    # 2. Geometry: Find the target corner of the L-shaped fence.
    with step(r, 'analyze_fence') as s:
        # Use the first two walls found.
        w1, w2 = walls[0], walls[1]
        
        # Extract normals for the walls. 
        # For a 'board', b.board.normal is the surface normal.
        # For other types, the axis is the long direction, so normal is perpendicular.
        def get_inner_normal(wall, target_pt):
            if wall.kind == 'board':
                n = wall.board.normal
            else:
                n = np.array([-wall.axis[1], wall.axis[0]])
            # Ensure the normal points into the room (towards the big box).
            return n if np.dot(n, target_pt - wall.center) > 0 else -n

        n1 = get_inner_normal(w1, box_big.center)
        n2 = get_inner_normal(w2, box_big.center)
        
        # The back wall faces the arm's base, so its inner normal points away from the base.
        # Dot product of inner normal and the vector from base to wall should be positive.
        if np.dot(n1, w1.center) > np.dot(n2, w2.center):
            n_back, n_side = n1, n2
            c_back, c_side = w1.center, w2.center
        else:
            n_back, n_side = n2, n1
            c_back, c_side = w2.center, w1.center

        # Find the inner corner (intersection of the two inner wall faces).
        # Line 1: n_back . (P - c_back) = 0
        # Line 2: n_side . (P - c_side) = 0
        A = np.array([n_back, n_side])
        B = np.array([np.dot(n_back, c_back), np.dot(n_side, c_side)])
        try:
            corner_inner = np.linalg.solve(A, B)
        except np.linalg.LinAlgError:
            return s.fail('perception')
        
        # Target center for the big box (flush in corner).
        w = box_big.length / 2
        target_xy = corner_inner + w * n_back + w * n_side
        s.note(msg=f"Target XY: {target_xy}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        # Use the gripper as a flat pusher.
        r.open(0.0)
        
        # Height for pushing.
        push_z = 0.02
        # TCP offset from the box center to the back of the pusher.
        # Box is ~12cm wide, gripper is ~8cm.
        # offset = (width/2) + small gap.
        offset = (box_big.length / 2) + 0.02
        
        # Sequence of pushes to align and corner the box:
        # 1. Push against the back wall.
        # 2. Push against the side wall.
        # 3. Push again against the back wall to ensure flush.
        push_dirs = [-n_back, -n_side, -n_back]
        
        for i, dir_push in enumerate(push_dirs):
            # Re-see the box to get current position.
            sc_curr = see(r)
            # Find the big box again (it might have moved).
            b_curr = None
            for p in sc_curr.all():
                if 0.10 < p.length < 0.14 and 0.08 < p.width < 0.14:
                    b_curr = p
                    break
            if b_curr is None:
                return s.fail('perception')
            
            # We push in the direction `dir_push`. 
            # The pusher (TCP) must be on the opposite side of the box.
            # Opposite side of dir_push is -dir_push.
            push_axis = -dir_push
            
            p_start = b_curr.center + offset * push_axis
            p_end = target_xy + offset * push_axis
            
            # Motion: approach -> descend -> push -> lift.
            r.move_line(np.r_[p_start, 0.06], topdown_R(0), 1.0)
            r.move_line(np.r_[p_start, push_z], topdown_R(0), 1.0)
            r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
            r.lift(0.06, topdown_R(0), 1.0)
            
        r.open(0.08)

    # 4. Action: Stack the small box on top of the big box.
    with step(r, 'stack_small_box') as s:
        sc_final = see(r)
        all_f = sc_final.all()
        
        # Re-identify boxes.
        box_big_f = None
        for p in all_f:
            if 0.10 < p.length < 0.14 and 0.08 < p.width < 0.14:
                box_big_f = p
                break
        box_small_f = min(all_f, key=lambda p: p.length)
        
        if box_big_f is None or box_small_f is None:
            return s.fail('perception')
        
        # Place small box on the top face of the big box.
        dest = place_on(box_big_f, box_small_f)
        
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

