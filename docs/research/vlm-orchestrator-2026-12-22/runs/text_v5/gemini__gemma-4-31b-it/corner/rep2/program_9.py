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
        
        # Walls are expected to be seen as boards.
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback: search for thin blocks that aren't the boxes.
            others = [b for b in blocks if b != box_big and b != box_small]
            boards = [b for b in others if b.width < 0.04]
            
        if len(boards) < 2:
            return s.fail('perception')
        
        s.note(msg=f"Big box: {box_big.center}, Small box: {box_small.center}")

    # 2. Geometry: Analyze fence to find the target corner.
    with step(r, 'analyze_fence') as s:
        inner_normals = []
        wall_centers = []
        for b in boards[:2]:
            # Extract the normal for the board.
            if b.kind == 'board':
                n_face = b.board.normal
            else:
                # Block axis is the long side; normal is perpendicular.
                n_face = np.array([-b.axis[1], b.axis[0]])
            
            # Ensure the normal points towards the big box (into the room).
            inner_n = n_face if np.dot(n_face, box_big.center - b.center) > 0 else -n_face
            inner_normals.append(inner_n)
            wall_centers.append(b.center)
        
        n1, n2 = inner_normals
        c1, c2 = wall_centers
        
        # Identify which is the back wall (faces the arm's base).
        # The back wall normal n_back points into the room; 
        # since it faces the base, n_back should point more towards (0,0).
        if np.dot(n1, -c1 / np.linalg.norm(c1)) > np.dot(n2, -c2 / np.linalg.norm(c2)):
            n_back, n_side = n1, n2
            c_back, c_side = c1, c2
        else:
            n_back, n_side = n2, n1
            c_back, c_side = c2, c1
        
        # The inner corner is the intersection of the two inner faces.
        # Line 1: n_back . (P - c_back) = 0
        # Line 2: n_side . (P - c_side) = 0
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
        offset = (w / 2) + 0.02  # TCP distance from box center.
        
        # Strategy: push against back wall, then side wall, then back again.
        push_directions = [n_back, n_side, n_back]
        
        for n_push in push_directions:
            # Update the current box position.
            sc_curr = see(r)
            blocks_curr = sc_curr.all('block')
            if not blocks_curr:
                return s.fail('perception')
            b_curr = max(blocks_curr, key=lambda b: b.length)
            
            # Start point is opposite the wall we push towards.
            p_start = b_curr.center + offset * n_push
            # End point pushes it until the center is at target_xy.
            p_end = target_xy + offset * n_push
            
            # Move to start, descend, push, lift.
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
        
        # Re-identify parts.
        box_big_f = max(blocks_final, key=lambda b: b.length)
        box_small_f = min(blocks_final, key=lambda b: b.length)
        
        # Place small box on the top face of the big box.
        dest = place_on(box_big_f, box_small_f)
        
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

