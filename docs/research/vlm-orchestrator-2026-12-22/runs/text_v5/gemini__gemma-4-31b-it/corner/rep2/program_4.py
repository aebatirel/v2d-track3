from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked, so it must be pushed.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the boxes
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Big box is the largest block; small box is the smallest.
        # Using length (largest dimension of the top face) to distinguish.
        box_big = max(blocks, key=lambda b: b.length)
        box_small = min(blocks, key=lambda b: b.length)
        
        # Identify the fence walls. They are described as thin boards standing on edge.
        boards = sc.all('board')
        if len(boards) < 2:
            # If not seen as 'board', look for thin 'block's
            others = [b for b in blocks if b != box_big and b != box_small]
            if len(others) >= 2:
                boards = others
            else:
                # If we still can't find the fence, we might fail, 
                # but let's try to proceed if we have a hint.
                pass

        if len(boards) < 2:
            return s.fail('perception')
            
        s.note(msg=f"Big box: {box_big.center}, Small box: {box_small.center}, Boards: {len(boards)}")

    # Phase 2: Calculate target for big box
    with step(r, 'calculate_target') as s:
        # Identify back wall and side wall.
        # Back wall faces the arm's base (normal has significant X component).
        b_back = None
        b_side = None
        
        # Heuristic: back wall is roughly square to the arm's reach (axis along Y, normal along X).
        # We'll pick the one with the largest normal X component as back wall.
        # We need the normal that points *towards* the robot.
        # The target corner is in front of the robot.
        
        best_back_score = -1
        for b in boards:
            # normal is board.board.normal for 'board' kind.
            # For 'block' kind, it might not exist. Use axis if necessary.
            norm = b.board.normal if b.kind == 'board' else np.array([1.0, 0.0])
            score = abs(norm[0])
            if score > best_back_score:
                best_back_score = score
                b_back = b
        
        for b in boards:
            if b != b_back:
                b_side = b
                break
        
        if b_back is None or b_side is None:
            return s.fail('perception')

        # Calculate intersection of board centerlines (the corner).
        p1, v1 = b_back.center, b_back.axis
        p2, v2 = b_side.center, b_side.axis
        
        # Line intersection: p1 + t*v1 = p2 + u*v2
        A = np.array([[v1[0], -v2[0]], [v1[1], -v2[1]]])
        B = np.array([p2[0] - p1[0], p2[1] - p1[1]])
        try:
            t = np.linalg.solve(A, B)[0]
            corner_center = p1 + t * v1
        except np.linalg.LinAlgError:
            corner_center = (p1 + p2) / 2
        
        # Target center for the big box is displaced from the corner by half the box size
        # and half the wall thickness (1cm total wall thickness).
        w = box_big.length
        thick = 0.01
        
        # Use the normals to determine the "inside" of the L.
        # Board normals point across the board. 
        # We assume they point towards the room (where the robot/box are).
        n_back = b_back.board.normal if b_back.kind == 'board' else np.array([1.0, 0.0])
        n_side = b_side.board.normal if b_side.kind == 'board' else np.array([0.0, 1.0])
        
        # Ensure normals point roughly towards the robot (base is at 0,0).
        # The big box is in front of the fence, so target is roughly distance from base.
        # We can use the big box's current position to ensure we move into the room.
        vec_to_box = box_big.center - corner_center
        if np.dot(n_back, vec_to_box) < 0: n_back = -n_back
        if np.dot(n_side, vec_to_box) < 0: n_side = -n_side
        
        target_xy = corner_center + (w/2 + thick/2) * n_back + (w/2 + thick/2) * n_side
        s.note(msg=f"Target big box center: {target_xy}")

    # Phase 3: Push the big box
    with step(r, 'push_big_box') as s:
        p_start = box_big.center
        p_end = target_xy
        v_push = p_end - p_start
        dist = np.linalg.norm(v_push)
        
        if dist < 0.01:
            s.note(msg="Big box already at target.")
        else:
            unit_v = v_push / dist
            # To push the box, the gripper must be behind the box's center.
            # We offset the gripper by slightly more than half the box length.
            push_offset = (box_big.length / 2) + 0.02
            p_grip_start = p_start - push_offset * unit_v
            p_grip_end = p_end - push_offset * unit_v
            
            # Use the gripper as a flat pusher (close it).
            r.open(0.0)
            
            # Execute push: Move above -> Lower -> Push -> Lift.
            # Box height is 3.0-3.8 cm. Push at z = 2.0 cm.
            r.move_line(np.r_[p_grip_start, 0.06], topdown_R(0), 1.0)
            r.move_line(np.r_[p_grip_start, 0.02], topdown_R(0), 1.0)
            r.move_line(np.r_[p_grip_end, 0.02], topdown_R(0), 2.0)
            r.lift(0.06, topdown_R(0), 1.0)
            r.open(0.08)

    # Phase 4: Place the small box
    with step(r, 'place_small_box') as s:
        # Refresh scene to find the updated positions.
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        box_big_now = max(blocks, key=lambda b: b.length)
        box_small_now = min(blocks, key=lambda b: b.length)
        
        # The goal is to place the small box on top of the big box.
        dest = place_on(box_big_now, box_small_now)
        
        held, why = pick_for(r, box_small_now, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
