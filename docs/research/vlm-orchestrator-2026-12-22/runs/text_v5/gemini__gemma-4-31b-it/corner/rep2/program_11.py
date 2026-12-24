from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls, 
    and put a small box on top of it.
    The big box is too wide to be picked up, so it must be pushed.
    """

    # 1. Perception: Identify boxes and fence walls.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # The small box is the smallest part by length.
        box_small = min(all_parts, key=lambda p: p.length)
        
        # The big box is the widest remaining part (~11-12 cm).
        others = [p for p in all_parts if p != box_small]
        box_big = max(others, key=lambda p: p.width)
        
        # The remaining long parts are the walls.
        walls = [p for p in others if p != box_big]
        if len(walls) < 2:
            return s.fail('perception')

        s.note(msg=f"Big box: {box_big.id}, Small box: {box_small.id}, Walls: {[w.id for w in walls]}")

    # 2. Geometry: Find the target corner of the L-shaped fence.
    with step(r, 'analyze_fence') as s:
        # Each wall is a long rectangle. The inner normal points into the L-shape.
        def get_inner_normal(wall, target_pt):
            if wall.kind == 'board':
                n = wall.board.normal
            else:
                # Use axis as long direction, normal is perpendicular.
                n = np.array([-wall.axis[1], wall.axis[0]])
            # Ensure the normal points into the room (towards the big box).
            return n if np.dot(n, target_pt - wall.center) > 0 else -n

        # Get inner normals for the two walls.
        n_walls = [get_inner_normal(w, box_big.center) for w in walls[:2]]
        
        # The back wall faces the arm's base, so its inner normal points generally towards the base.
        # n_back should be the normal most anti-aligned with the vector from base to wall center.
        dots = [np.dot(n_walls[i], walls[i].center) for i in range(2)]
        if dots[0] < dots[1]:
            n_back, n_side = n_walls[0], n_walls[1]
            c_back, c_side = walls[0].center, walls[1].center
        else:
            n_back, n_side = n_walls[1], n_walls[0]
            c_back, c_side = walls[1].center, walls[0].center

        # Find the inner corner (intersection of the two inner wall faces).
        # Face 1: n_back . (P - c_back) = 0
        # Face 2: n_side . (P - c_side) = 0
        A = np.array([n_back, n_side])
        B = np.array([np.dot(n_back, c_back), np.dot(n_side, c_side)])
        try:
            corner_inner = np.linalg.solve(A, B)
        except np.linalg.LinAlgError:
            return s.fail('perception')
        
        # Target center for the big box (flush in corner).
        # Offset by half-width in the direction of the inner normals.
        w_half = box_big.length / 2
        target_xy = corner_inner + w_half * n_back + w_half * n_side
        s.note(msg=f"Target XY: {target_xy}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        # Use the gripper as a flat pusher.
        r.open(0.0)
        
        # Height for pushing (above table, below box top).
        push_z = 0.02
        # TCP offset from the box center to the pusher (approx w/2 + small gap).
        offset = (box_big.length / 2) + 0.01
        
        # Sequence of pushes to align and corner the box.
        # Pushing against wall i means moving in direction -n_i.
        # TCP must be at box_center - offset * (-n_i) = box_center + offset * n_i.
        push_normals = [n_back, n_side, n_back]
        
        for i, n_push in enumerate(push_normals):
            # Re-see the box to get its current updated position and orientation.
            sc_curr = see(r)
            # Find the big box by id.
            b_curr = sc_curr.get(box_big)
            if b_curr is None:
                # Fallback: find by size.
                b_curr = None
                for p in sc_curr.all():
                    if 0.10 < p.length < 0.14 and 0.08 < p.width < 0.14:
                        b_curr = p
                        break
                if b_curr is None:
                    return s.fail('perception')
            
            # The push direction is -n_push. 
            # The TCP starts at the box's current position and ends at the target.
            p_start = b_curr.center + offset * n_push
            p_end = target_xy + offset * n_push
            
            # Motion: approach -> descend -> push -> lift.
            # Use topdown_R(0) as a generic orientation for the pusher.
            r.move_line(np.r_[p_start, 0.06], topdown_R(0), 1.0)
            r.move_line(np.r_[p_start, push_z], topdown_R(0), 1.0)
            r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
            r.lift(0.06, topdown_R(0), 1.0)
            
        r.open(0.08)

    # 4. Action: Stack the small box on top of the big box.
    with step(r, 'stack_small_box') as s:
        sc_final = see(r)
        # Re-identify the big box and small box in the final scene.
        box_big_f = sc_final.get(box_big)
        if box_big_f is None:
            for p in sc_final.all():
                if 0.10 < p.length < 0.14 and 0.08 < p.width < 0.14:
                    box_big_f = p
                    break
        
        box_small_f = sc_final.get(box_small)
        if box_small_f is None:
            box_small_f = min(sc_final.all(), key=lambda p: p.length)
        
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

ACTION: TEST
