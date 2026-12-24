from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and put a small box on top.
    The big box is wider than the gripper, so it must be pushed.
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
        
        # Walls can be seen as boards or blocks.
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback: find thin blocks that aren't the boxes.
            others = [b for b in blocks if b != box_big and b != box_small]
            boards = [b for b in others if b.width < 0.04]
            
        if len(boards) < 2:
            return s.fail('perception')
        
        s.note(msg=f"Big box found: {box_big.center}, Small box found: {box_small.center}")

    # 2. Geometry: Analyze fence to find the target corner.
    with step(r, 'analyze_fence') as s:
        # We need the normals of the inner faces (pointing into the room).
        inner_normals = []
        wall_centers = []
        for b in boards[:2]:
            # For a board, we use board.board.normal. For a block, we use its axis.
            if b.kind == 'board':
                n = b.board.normal
            else:
                # Block axis is the long side; normal is perpendicular.
                n = np.array([-b.axis[1], b.axis[0]])
            
            # Ensure the normal points towards the big box.
            if np.dot(n, box_big.center - b.center) < 0:
                n = -n
            
            inner_normals.append(n)
            wall_centers.append(b.center)
        
        n1, n2 = inner_normals
        c1, c2 = wall_centers
        
        # Identify which is the back wall. The back wall faces the base (inner normal approx [1, 0]).
        if np.dot(n1, np.array([1.0, 0.0])) < np.dot(n2, np.array([1.0, 0.0])):
            n_back, n_side = n2, n1
            c_back, c_side = c2, c1
        else:
            n_back, n_side = n1, n2
            c_back, c_side = c1, c2
        
        # The inner corner is the intersection of the two inner faces.
        # Simplified intersection of lines: n_back . (P - c_back) = 0 and n_side . (P - c_side) = 0.
        A = np.array([n_back, n_side])
        B = np.array([np.dot(n_back, c_back), np.dot(n_side, c_side)])
        try:
            corner_inner = np.linalg.solve(A, B)
        except np.linalg.LinAlgError:
            return s.fail('perception')
        
        # Target center for the big box (flush in corner).
        w = box_big.length
        target_xy = corner_inner + (w/2) * n_back + (w/2) * n_side
        s.note(msg=f"Target XY: {target_xy}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        # Close gripper to act as a flat pusher.
        r.open(0.0)
        
        push_z = 0.02  # Push mid-height of the box.
        # Offset the TCP so the closed jaws are against the box face.
        # TCP is center of jaws. To push the box center from B to T in direction -n, 
        # we position TCP at B + offset*n and move to T + offset*n.
        offset = (w / 2) + 0.02
        
        # Sequence of pushes to align and corner the box.
        # 1. Push against back wall. 2. Push against side wall. 3. Push against back wall.
        push_directions = [n_back, n_side, n_back]
        
        for n_push in push_directions:
            # Update the current box position before each push.
            sc_curr = see(r)
            blocks_curr = sc_curr.all('block')
            if not blocks_curr:
                return s.fail('perception')
            b_curr = max(blocks_curr, key=lambda b: b.length)
            
            # Start position: opposite side of the box from the wall we are pushing towards.
            p_start = b_curr.center + offset * n_push
            p_end = target_xy + offset * n_push
            
            # Execution: approach, descend, push, lift.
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
        
        # Re-identify the big box (now in corner) and small box.
        box_big_f = max(blocks_final, key=lambda b: b.length)
        box_small_f = min(blocks_final, key=lambda b: b.length)
        
        # place_on defines the target center and height.
        dest = place_on(box_big_f, box_small_f)
        
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
