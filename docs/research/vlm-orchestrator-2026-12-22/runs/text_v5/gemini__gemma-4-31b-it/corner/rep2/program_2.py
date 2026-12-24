from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and put a small box on top.
    The big box is too wide to be picked, so it must be pushed.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        # The big box, small box, and fence can be seen as various kinds.
        # Based on simulation traces, big box is often a 'tray', small box a 'block',
        # and the fence (L-shaped) can be seen as 'tray' or 'board'.
        
        # Identify all potential box parts
        candidates = sc.all('tray') + sc.all('block')
        if len(candidates) < 2:
            return s.fail('perception')
        
        # Big box is the largest of the block/tray candidates.
        box_big = max(candidates, key=lambda b: b.length)
        # Small box is the smallest.
        box_small = min(candidates, key=lambda b: b.length)
        
        # Fence walls: look for 'board's or the remaining 'tray'.
        boards = sc.all('board')
        fence_tray = sc.find('tray', exclude=[box_big])
        
        if not boards and fence_tray is None:
            return s.fail('perception')
        
        s.note(f"Big box: {box_big.center}, Small box: {box_small.center}")

    with step(r, 'calculate_target') as s:
        # Determine the target center for the big box in the corner.
        if boards:
            # If fence is seen as boards, calculate the corner from their axes.
            b_back = None
            for b in boards:
                # Back wall faces the arm's base (normal roughly along X-axis).
                if abs(b.board.normal[0]) > 0.7:
                    b_back = b
                    break
            if b_back is None: b_back = boards[0]
            b_side = boards[1] if len(boards) > 1 and boards[0] == b_back else boards[0]
            
            p1, v1 = b_back.center, b_back.axis
            p2, v2 = b_side.center, b_side.axis
            det = -v1[0] * v2[1] + v1[1] * v2[0]
            if abs(det) < 1e-6:
                target_xy = fence_tray.center if fence_tray else box_big.center
            else:
                t = ((p2[0] - p1[0]) * (-v2[1]) - (p2[1] - p1[1]) * (-v2[0])) / det
                corner = p1 + t * v1
                w = box_big.length
                u_back = np.sign(np.dot(v1, box_big.center - corner)) * v1
                u_side = np.sign(np.dot(v2, box_big.center - corner)) * v2
                target_xy = corner + (w / 2) * u_back + (w / 2) * u_side
        elif fence_tray:
            # If fence is seen as a single tray (bounding box of L), its center is a good target.
            target_xy = fence_tray.center
        else:
            return s.fail('perception')
            
        s.note(f"Target big box center: {target_xy}")

    with step(r, 'push_big_box') as s:
        # Push the big box towards the target center.
        p_start = box_big.center
        p_end = target_xy
        v_push = p_end - p_start
        dist = np.linalg.norm(v_push)
        
        if dist < 0.01:
            s.note("Big box already at target.")
        else:
            unit_v = v_push / dist
            # Push from the face opposite to the corner.
            push_offset = (box_big.length / 2) + 0.02
            p_push_start = p_start - push_offset * unit_v
            p_push_end = p_end - push_offset * unit_v
            
            # Ensure pusher is within reach (approx 24cm).
            def clamp(p):
                m = np.linalg.norm(p)
                return p * (0.24 / m) if m > 0.24 else p
            
            p_push_start = clamp(p_push_start)
            p_push_end = clamp(p_push_end)
            
            r.open(0.08)
            # Approach, Lower, Push, Lift.
            r.move_line(np.r_[p_push_start, 0.06], topdown_R(0), 1.0)
            r.move_line(np.r_[p_push_start, 0.02], topdown_R(0), 1.0)
            r.move_line(np.r_[p_push_end, 0.02], topdown_R(0), 2.0)
            r.lift(0.06, topdown_R(0), 1.0)

    with step(r, 'place_small_box') as s:
        # Refresh look to find the big box's new position and the small box.
        sc = see(r)
        candidates = sc.all('tray') + sc.all('block')
        if len(candidates) < 2:
            return s.fail('perception')
        
        # Small box is the smaller one.
        box_small_now = min(candidates, key=lambda b: b.length)
        # Big box is the larger one.
        box_big_now = max(candidates, key=lambda b: b.length)
        
        # Place small box on top of the big box.
        dest = place_on(box_big_now, box_small_now)
        
        held, why = pick_for(r, box_small_now, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

