from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and put a small box on top.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        # Big box is square, small box is cube.
        # The big box is too wide to pick, it's the larger of the 'block's.
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Big box is wider (10.5-12cm) than the small box (3.0-3.6cm).
        box_big = max(blocks, key=lambda b: b.length)
        box_small = min(blocks, key=lambda b: b.length)
        
        # Fence walls are identified as boards.
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        # The back wall faces the arm's base within 12 degrees.
        # Its normal is roughly along the x-axis.
        b_back = None
        for b in boards:
            # Normal of the board should be close to +/- X
            if abs(b.board.normal[0]) > 0.9:
                b_back = b
                break
        
        if b_back is None:
            # Fallback: just pick one
            b_back = boards[0]
        
        b_side = boards[1] if boards[0] == b_back else boards[0]
        
        s.note(f"Big box: {box_big.center}, Small box: {box_small.center}")

    with step(r, 'calculate_target') as s:
        # Calculate the corner C where the two walls meet.
        # Line 1: b_back.center + t * b_back.axis
        # Line 2: b_side.center + s * b_side.axis
        p1 = b_back.center
        v1 = b_back.axis
        p2 = b_side.center
        v2 = b_side.axis
        
        # Solve p1 + t*v1 = p2 + s*v2
        # t*v1.x - s*v2.x = p2.x - p1.x
        # t*v1.y - s*v2.y = p2.y - p1.y
        det = -v1[0] * v2[1] + v1[1] * v2[0]
        if abs(det) < 1e-6:
            return s.fail('perception')
        
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        t = (dx * (-v2[1]) - dy * (-v2[0])) / det
        corner = p1 + t * v1
        
        # Target center is corner shifted by w/2 along each wall's axis
        # pointing towards the big box.
        w = box_big.box.size[0]
        u_back = np.sign(np.dot(v1, box_big.center - corner)) * v1
        u_side = np.sign(np.dot(v2, box_big.center - corner)) * v2
        t_big_xy = corner + (w / 2) * u_back + (w / 2) * u_side
        s.note(f"Target big box center: {t_big_xy}")

    with step(r, 'push_big_box') as s:
        # Push from the big box's current center towards the target.
        # Pushing at a height z = 0.015m to be below the wall top (2.5-3cm)
        # but high enough to avoid too much friction.
        v_push = t_big_xy - box_big.center
        dist = np.linalg.norm(v_push)
        if dist < 0.01:
            # Already close enough, just skip pushing or do a tiny nudge.
            unit_v = np.array([1.0, 0.0])
        else:
            unit_v = v_push / dist
        
        # The pusher point is on the face of the box opposite to the corner.
        push_offset = (w / 2) + 0.02
        p_start = box_big.center - push_offset * unit_v
        p_end = t_big_xy - push_offset * unit_v
        
        # The big box is roughly 20-22.5 cm from base.
        # The pusher might be at ~27 cm, which could be slightly out of reach.
        # We use a safe reach distance (approx 24 cm).
        def clamp_to_reach(p):
            mag = np.linalg.norm(p)
            if mag > 0.24:
                return p * (0.24 / mag)
            return p
        
        p_start = clamp_to_reach(p_start)
        p_end = clamp_to_reach(p_end)
        
        r.open(0.08)
        # Approach
        r.move_line(np.r_[p_start, 0.06], topdown_R(0), 1.0)
        # Lower to push height
        r.move_line(np.r_[p_start, 0.015], topdown_R(0), 1.0)
        # Push
        r.move_line(np.r_[p_end, 0.015], topdown_R(0), 2.0)
        # Lift
        r.lift(0.06, topdown_R(0), 1.0)

    with step(r, 'place_small_box') as s:
        # Look again to find the big box (now in corner) and small box.
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Again, identify by size.
        box_big_now = max(blocks, key=lambda b: b.length)
        box_small_now = min(blocks, key=lambda b: b.length)
        
        # Place small box on top of the big box.
        # Use a center position for the small box.
        dest = place_on(box_big_now, box_small_now)
        
        held, why = pick_for(r, box_small_now, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

