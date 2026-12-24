from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked, so it must be pushed.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        # Identify all potential box/fence parts.
        # Big box (~11cm), small box (~3.5cm), fence (L-shaped).
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 2:
            return s.fail('perception')
        
        # Big box is the largest among block/tray candidates.
        box_big = max(candidates, key=lambda b: b.length)
        # Small box is the smallest.
        box_small = min(candidates, key=lambda b: b.length)
        
        # The fence walls are likely 'board's.
        boards = sc.all('board')
        
        # If fence is not seen as boards, try to find them in the candidates (excluding boxes).
        if not boards:
            others = [c for c in candidates if c != box_big and c != box_small]
            # If there are blocks/trays left, they might be the fence.
            # But for the target, we really need the boards' geometry.
            pass

        s.note(msg=f"Big box: {box_big.center}, Small box: {box_small.center}")

    with step(r, 'calculate_target') as s:
        # Target for big box: flush in the corner.
        # The fence: back wall faces arm (normal ~ [1, 0]), side wall is left or right.
        if boards and len(boards) >= 2:
            # Find back and side walls.
            b_back = None
            b_side = None
            for b in boards:
                if abs(b.board.normal[0]) > 0.7:
                    b_back = b
                elif abs(b.board.normal[1]) > 0.7:
                    b_side = b
            
            if b_back is None or b_side is None:
                # Fallback: take the first two boards.
                b_back, b_side = boards[0], boards[1]

            # Corner is where the centerlines of the boards intersect.
            p1, v1 = b_back.center, b_back.axis
            p2, v2 = b_side.center, b_side.axis
            
            # Intersection of lines p1 + t*v1 and p2 + u*v2.
            # v1_x * t - v2_x * u = p2_x - p1_x
            # v1_y * t - v2_y * u = p2_y - p1_y
            A = np.array([[v1[0], -v2[0]], [v1[1], -v2[1]]])
            B = np.array([p2[0] - p1[0], p2[1] - p1[1]])
            try:
                t = np.linalg.solve(A, B)[0]
                corner_center = p1 + t * v1
            except np.linalg.LinAlgError:
                corner_center = (p1 + p2) / 2
            
            # The box should be inside the L.
            # We move from the center-intersection to the target box center.
            # The distance is (w/2 + thickness/2) from each center-line.
            w = box_big.length
            thick = 0.01
            
            # Determine direction towards the room (opposite to board normals).
            # The fence faces the arm, so the interior of the L is towards the base.
            # Actually, let's use the big box's current position to determine "inside".
            vec_to_box = box_big.center - corner_center
            
            # Target center is displaced from corner_center along board axes.
            # Project vec_to_box onto v1 and v2 to find signs.
            s1 = np.sign(np.dot(vec_to_box, v1))
            s2 = np.sign(np.dot(vec_to_box, v2))
            
            target_xy = corner_center + s1 * (w/2 + thick/2) * v1 + s2 * (w/2 + thick/2) * v2
        else:
            # If boards aren't found, we use a heuristic: the big box's target 
            # is likely just shifted from its current position towards the fence.
            # This is a fallback.
            target_xy = box_big.center - 0.05 * np.array([1, 0]) # Dummy shift
            s.note(msg="Using fallback target_xy")

        s.note(msg=f"Target big box center: {target_xy}")

    with step(r, 'push_big_box') as s:
        # Push big box from the outside towards the corner.
        p_start = box_big.center
        p_end = target_xy
        v_push = p_end - p_start
        dist = np.linalg.norm(v_push)
        
        if dist < 0.01:
            s.note(msg="Big box already at target.")
        else:
            unit_v = v_push / dist
            # Push from the face opposite the target.
            push_offset = (box_big.length / 2) + 0.02
            p_push_start = p_start - push_offset * unit_v
            p_push_end = p_end - push_offset * unit_v
            
            # Ensure we don't go out of reach (SO-101 range ~ 25cm).
            def clamp(p):
                m = np.linalg.norm(p)
                return p * (0.23 / m) if m > 0.23 else p
            
            p_push_start = clamp(p_push_start)
            p_push_end = clamp(p_push_end)
            
            r.open(0.08)
            # Move above, lower to mid-height of box, push, lift.
            r.move_line(np.r_[p_push_start, 0.06], topdown_R(0), 1.0)
            r.move_line(np.r_[p_push_start, 0.02], topdown_R(0), 1.0)
            r.move_line(np.r_[p_push_end, 0.02], topdown_R(0), 2.0)
            r.lift(0.06, topdown_R(0), 1.0)

    with step(r, 'place_small_box') as s:
        # Look again to get the current poses.
        sc = see(r)
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 2:
            return s.fail('perception')
        
        # Small box is the smaller one, big is the larger.
        box_small_now = min(candidates, key=lambda b: b.length)
        box_big_now = max(candidates, key=lambda b: b.length)
        
        # Place small box on top of the big box.
        # place_on uses the base's center and top.
        dest = place_on(box_big_now, box_small_now)
        
        held, why = pick_for(r, box_small_now, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
