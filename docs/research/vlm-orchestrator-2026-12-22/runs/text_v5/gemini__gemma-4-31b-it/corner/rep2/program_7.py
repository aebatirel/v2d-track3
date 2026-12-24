from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and put a small box on top of it.
    The big box is too wide for the gripper (10.5-12 cm), so it must be pushed.
    """
    
    # 1. Perception: Identify boxes and fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Big box is the largest block; small box is the smallest.
        box_big = max(blocks, key=lambda b: b.length)
        box_small = min(blocks, key=lambda b: b.length)
        
        boards = sc.all('board')
        # Fallback if walls are seen as blocks
        if len(boards) < 2:
            others = [b for b in blocks if b != box_big and b != box_small]
            boards = [b for b in others if b.width < 0.04]
            
        if len(boards) < 2:
            return s.fail('perception')
        
        s.note(msg=f"Big box: {box_big.center}, Small box: {box_small.center}, Boards: {len(boards)}")

    # 2. Geometry: Analyze fence to find the target corner.
    with step(r, 'analyze_fence') as s:
        # The back wall faces the base (normal approx [-1, 0]).
        b_back = None
        best_score = -1
        for b in boards:
            # Get the normal pointing into the room.
            n = b.board.normal if b.kind == 'board' else np.array([-b.axis[1], b.axis[0]])
            score = np.dot(n, np.array([-1.0, 0.0]))
            if score > best_score:
                best_score = score
                b_back = b
        
        b_side = next((b for b in boards if b != b_back), None)
        if b_back is None or b_side is None:
            return s.fail('perception')
        
        # Normals pointing into the room (away from the wall material).
        n_back = b_back.board.normal if b_back.kind == 'board' else np.array([-b_back.axis[1], b_back.axis[0]])
        n_side = b_side.board.normal if b_side.kind == 'board' else np.array([-b_side.axis[1], b_side.axis[0]])
        
        # Verify normals point toward the box.
        if np.dot(n_back, box_big.center - b_back.center) < 0: n_back = -n_back
        if np.dot(n_side, box_big.center - b_side.center) < 0: n_side = -n_side

        # Solve for the inner corner intersection (where the two walls meet).
        # Equation: (C - b_center) . n = thickness / 2
        thick = 0.01
        rhs_back = np.dot(b_back.center, n_back) + thick/2
        rhs_side = np.dot(b_side.center, n_side) + thick/2
        
        A = np.array([[n_back[0], n_back[1]], [n_side[0], n_side[1]]])
        B = np.array([rhs_back, rhs_side])
        try:
            corner_inner = np.linalg.solve(A, B)
        except np.linalg.LinAlgError:
            return s.fail('perception')
        
        # Target center for big box (flush in corner).
        w = box_big.length
        target_xy = corner_inner + (w/2) * n_back + (w/2) * n_side
        s.note(msg=f"Target XY: {target_xy}, n_back: {n_back}, n_side: {n_side}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        r.open(0.0) # Close gripper to act as a pusher.
        
        push_z = 0.02 # Mid-height of 3-3.8 cm box.
        offset = (w / 2) + 0.015
        
        # We use a sequences of pushes: toward back wall, then side wall, then back wall again.
        # This helps align the box and minimize rotation.
        push_dirs = [n_back, n_side, n_back]
        
        for i, n_push in enumerate(push_dirs):
            # current_box is updated each loop to account for movement.
            sc_curr = see(r)
            b_curr = max(sc_curr.all('block'), key=lambda b: b.length)
            
            # The pusher must be on the opposite side of the box from the wall it's pushing toward.
            # To push in direction n_push, TCP is at center - offset * n_push.
            p_start = b_curr.center - offset * n_push
            p_end = target_xy - offset * n_push
            
            # TCP path: approach, descend, push, lift.
            r.move_line(np.r_[p_start, 0.06], topdown_R(0), 1.0)
            r.move_line(np.r_[p_start, push_z], topdown_R(0), 1.0)
            r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
            r.lift(0.06, topdown_R(0), 1.0)
            
        r.open(0.08)

    # 4. Action: Stack the small box on top of the big box.
    with step(r, 'stack_small_box') as s:
        sc_final = see(r)
        blocks_final = sc_final.all('block')
        if len(blocks_final) < 2:
            return s.fail('perception')
        
        box_big_f = max(blocks_final, key=lambda b: b.length)
        box_small_f = min(blocks_final, key=lambda b: b.length)
        
        dest = place_on(box_big_f, box_small_f)
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
