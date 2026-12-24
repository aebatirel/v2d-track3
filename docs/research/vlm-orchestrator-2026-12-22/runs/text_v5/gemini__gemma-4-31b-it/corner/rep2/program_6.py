from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls,
    and put a small box on top of it.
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
        # Boards are expected to be the fence.
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback: find thin blocks that aren't our boxes.
            others = [b for b in blocks if b != box_big and b != box_small]
            boards = [b for b in others if b.width < 0.03]
            
        if len(boards) < 2:
            return s.fail('perception')
        
        s.note(msg=f"Big box: {box_big.center}, Small box: {box_small.center}, Boards: {len(boards)}")

    # Phase 2: Analyze Fence Geometry
    with step(r, 'analyze_fence') as s:
        # Identify back wall and side wall.
        # Back wall runs roughly square to the arm's reach: faces arm's base.
        # Normal n_back (pointing into the room) should be roughly [-1, 0].
        b_back = None
        b_side = None
        
        best_back_score = -1
        for b in boards:
            # Get normal (pointing into the room).
            norm = b.board.normal if b.kind == 'board' else np.array([-b.axis[1], b.axis[0]])
            # Score based on how well it aligns with the direction toward the base (-x).
            score = np.dot(norm, np.array([-1.0, 0.0]))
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

        # Normals pointing into the room (away from the wall material).
        n_back = b_back.board.normal if b_back.kind == 'board' else np.array([-b_back.axis[1], b_back.axis[0]])
        n_side = b_side.board.normal if b_side.kind == 'board' else np.array([-b_side.axis[1], b_side.axis[0]])
        
        # Double-check normals point from the wall toward the box.
        # Note: we use the first look's positions.
        vec_to_box = box_big.center - b_back.center
        if np.dot(n_back, vec_to_box) < 0: n_back = -n_back
        vec_to_box_side = box_big.center - b_side.center
        if np.dot(n_side, vec_to_box_side) < 0: n_side = -n_side

        # Compute the corner (intersection of centerlines).
        p1, v1 = b_back.center, b_back.axis
        p2, v2 = b_side.center, b_side.axis
        
        A = np.array([[v1[0], -v2[0]], [v1[1], -v2[1]]])
        B = np.array([p2[0] - p1[0], p2[1] - p1[1]])
        try:
            t = np.linalg.solve(A, B)[0]
            corner_center = p1 + t * v1
        except np.linalg.LinAlgError:
            corner_center = (p1 + p2) / 2
        
        # Target center for the big box (flush in the corner).
        # Wall thickness is 1 cm, so the inner face is 0.5 cm from centerline.
        w = box_big.length
        thick_half = 0.005
        target_xy = corner_center + (w/2 + thick_half) * n_back + (w/2 + thick_half) * n_side
        s.note(msg=f"Target XY: {target_xy}, n_back: {n_back}, n_side: {n_side}")

    # Phase 3: Push the big box into the corner.
    # Strategy: Push against the back wall first, then against the side wall.
    with step(r, 'push_big_box') as s:
        r.open(0.0) # Close gripper to use as a pusher.
        
        # Push height: mid-height of the box (3.0-3.8 cm).
        push_z = 0.02
        # TCP offset to be slightly outside the box's face.
        tcp_off = (w / 2) + 0.015

        # Step A: Push against the back wall.
        # Gripper positions itself opposite to the back wall and pushes toward it.
        p_start_back = box_big.center + tcp_off * n_back
        p_end_back = target_xy + tcp_off * n_back
        
        # Approach and push.
        r.move_line(np.r_[p_start_back, 0.06], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start_back, push_z], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end_back, push_z], topdown_R(0), 2.0)
        r.lift(0.06, topdown_R(0), 1.0)
        
        # Step B: Push against the side wall.
        # Refresh scene to see where the box is now.
        sc_mid = see(r)
        box_big_now = max(sc_mid.all('block'), key=lambda b: b.length)
        
        p_start_side = box_big_now.center + tcp_off * n_side
        p_end_side = target_xy + tcp_off * n_side
        
        r.move_line(np.r_[p_start_side, 0.06], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start_side, push_z], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end_side, push_z], topdown_R(0), 2.0)
        r.lift(0.06, topdown_R(0), 1.0)
        r.open(0.08)

    # Phase 4: Place the small box on top of the big box.
    with step(r, 'stack_small_box') as s:
        sc_final = see(r)
        blocks_final = sc_final.all('block')
        if len(blocks_final) < 2:
            return s.fail('perception')
        
        box_big_final = max(blocks_final, key=lambda b: b.length)
        box_small_final = min(blocks_final, key=lambda b: b.length)
        
        # Place the small box on top of the big box.
        dest = place_on(box_big_final, box_small_final)
        
        held, why = pick_for(r, box_small_final, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
