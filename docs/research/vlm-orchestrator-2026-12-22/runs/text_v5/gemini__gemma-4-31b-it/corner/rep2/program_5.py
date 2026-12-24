from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked up, so it must be pushed.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the boxes
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Big box is the largest block; small box is the smallest.
        box_big = max(blocks, key=lambda b: b.length)
        box_small = min(blocks, key=lambda b: b.length)
        
        # Identify the fence walls. 
        # In the simulation, fence walls are usually identified as 'board'.
        boards = sc.all('board')
        if len(boards) < 2:
            # If not 'board', look for thin 'block's that are not the boxes.
            others = [b for b in blocks if b != box_big and b != box_small]
            # Filter for parts that are thin (e.g., width < 2cm) and standing up.
            boards = [b for b in others if b.width < 0.02]
            
        if len(boards) < 2:
            return s.fail('perception')
        
        s.note(msg=f"Big box: {box_big.center}, Small box: {box_small.center}, Boards: {len(boards)}")

    # Phase 2: Calculate target for big box
    with step(r, 'calculate_target') as s:
        # Identify back wall and side wall.
        # Back wall runs roughly square to the arm's reach (normal roughly +/- [1, 0]).
        b_back = None
        b_side = None
        
        # We look for the board whose normal has the largest X component.
        best_back_score = -1
        for b in boards:
            norm = b.board.normal if b.kind == 'board' else np.array([0.0, 0.0])
            if norm is None or np.linalg.norm(norm) < 0.1:
                # Fallback for blocks: the axis is the long direction, normal is across.
                norm = np.array([-b.axis[1], b.axis[0]])
            
            score = abs(norm[0])
            if score > best_back_score:
                best_back_score = score
                b_back = b
        
        # The other board is the side wall.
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
        # and half the wall thickness (1cm total wall thickness, so 0.5cm from centerline).
        w = box_big.length
        thick_half = 0.005
        
        # Determine the "inside" normals of the L-fence (pointing into the room).
        n_back = b_back.board.normal if b_back.kind == 'board' else np.array([-b_back.axis[1], b_back.axis[0]])
        n_side = b_side.board.normal if b_side.kind == 'board' else np.array([-b_side.axis[1], b_side.axis[0]])
        
        # The target is in front of the walls relative to the room.
        # We ensure normals point from the walls toward the big box's current position.
        vec_to_box = box_big.center - corner_center
        if np.dot(n_back, vec_to_box) < 0: n_back = -n_back
        if np.dot(n_side, vec_to_box) < 0: n_side = -n_side
        
        target_xy = corner_center + (w/2 + thick_half) * n_back + (w/2 + thick_half) * n_side
        s.note(msg=f"Target big box center: {target_xy}")

    # Phase 3: Push the big box into the corner.
    # We use a two-stage push to align the box: first against the back wall, then against the side wall.
    with step(r, 'push_big_box') as s:
        # We'll use the gripper as a flat pusher (jaws closed).
        r.open(0.0)
        
        # The robot pushes the box by applying force on the face opposite to the wall.
        # Offset the gripper so it's behind the center of the box's face.
        offset_dist = (box_big.length / 2) + 0.02
        push_z = 0.02 # Push at 2cm height (box is 3-3.8cm)

        # Step A: Push against the back wall.
        # Gripper moves in direction -n_back.
        p_start_back = box_big.center + offset_dist * n_back
        p_end_back = target_xy + offset_dist * n_back
        
        # Move to push start, then push.
        r.move_line(np.r_[p_start_back, 0.06], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start_back, push_z], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end_back, push_z], topdown_R(0), 2.0)
        r.lift(0.06, topdown_R(0), 1.0)
        
        # Step B: Push against the side wall.
        # Refresh scene to find where the box ended up.
        sc_mid = see(r)
        box_big_now = max(sc_mid.all('block'), key=lambda b: b.length)
        
        p_start_side = box_big_now.center + offset_dist * n_side
        p_end_side = target_xy + offset_dist * n_side
        
        r.move_line(np.r_[p_start_side, 0.06], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start_side, push_z], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end_side, push_z], topdown_R(0), 2.0)
        r.lift(0.06, topdown_R(0), 1.0)
        r.open(0.08)

    # Phase 4: Place the small box on top of the big box.
    with step(r, 'place_small_box') as s:
        # Final look to find the boxes' current positions.
        sc_final = see(r)
        blocks_final = sc_final.all('block')
        if len(blocks_final) < 2:
            return s.fail('perception')
        
        box_big_final = max(blocks_final, key=lambda b: b.length)
        box_small_final = min(blocks_final, key=lambda b: b.length)
        
        # Define place on top of the big box.
        dest = place_on(box_big_final, box_small_final)
        
        # Pick the small box for this destination.
        held, why = pick_for(r, box_small_final, dest)
        if held is None:
            return s.fail(why)
        
        # Put it on top.
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
