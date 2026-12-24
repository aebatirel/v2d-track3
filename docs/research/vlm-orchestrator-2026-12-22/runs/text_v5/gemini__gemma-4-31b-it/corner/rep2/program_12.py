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

        # Small box: smallest block
        blocks = [p for p in all_parts if p.kind == 'block']
        if not blocks:
            return s.fail('perception')
        box_small = min(blocks, key=lambda p: p.length)
        
        # Big box: largest remaining block/part (~11-12 cm)
        others = [p for p in all_parts if p != box_small]
        box_big = max(others, key=lambda p: p.length)
        
        # Walls: remaining two parts
        walls = [p for p in others if p != box_big]
        if len(walls) < 2:
            return s.fail('perception')

        s.note(msg=f"Big box: {box_big.id}, Small box: {box_small.id}, Walls: {[w.id for w in walls]}")

    # 2. Geometry: Analyze fence and target corner.
    with step(r, 'analyze_fence') as s:
        # The back wall's inner normal (n_back) points towards the arm's base.
        # We identify it as the wall whose center is roughly perpendicular to the base.
        # Or more simply, the one whose inner normal is most aligned with the radial vector from wall to base.
        
        def get_inner_normal(wall, reference_pt):
            # If it's a board, use its normal; otherwise use the perpendicular to its axis.
            if wall.kind == 'board':
                n = wall.board.normal
            else:
                n = np.array([-wall.axis[1], wall.axis[0]])
            # Inner normal points towards the box.
            return n if np.dot(n, reference_pt - wall.center) > 0 else -n

        # The back wall's inner normal points generally towards the arm's base (0,0).
        # We compare the two walls to see which one's inner normal is more aligned with -wall.center.
        n0 = get_inner_normal(walls[0], np.array([0, 0]))
        n1 = get_inner_normal(walls[1], np.array([0, 0]))
        
        # The back wall is the one where the inner normal is most aligned with the vector towards base.
        # But a safer way: the back wall faces the base. 
        # Let's assume the wall with the center furthest from the base along the arm's azimuth is the back wall.
        # Actually, the prompt says the back wall faces the arm's base within 12 deg.
        # So the inner normal n_back is approx -radial(C_back).
        
        # Identify which wall is the back wall based on radial alignment.
        r0 = walls[0].center / (np.linalg.norm(walls[0].center) + 1e-6)
        r1 = walls[1].center / (np.linalg.norm(walls[1].center) + 1e-6)
        
        # The back wall normal is roughly -r.
        # We'll pick the wall whose get_inner_normal(wall, [0,0]) is most aligned with -r.
        score0 = np.dot(n0, -r0)
        score1 = np.dot(n1, -r1)
        
        if score0 > score1:
            back_wall, side_wall = walls[0], walls[1]
            n_back = n0
        else:
            back_wall, side_wall = walls[1], walls[0]
            n_back = n1
            
        n_side = get_inner_normal(side_wall, box_big.center)
        
        # Intersection of the two wall lines (the inner corner).
        # Wall 1: P = C_back + t * axis_back
        # Wall 2: P = C_side + u * axis_side
        a_back = back_wall.axis if back_wall.kind != 'board' else back_wall.board.axis
        a_side = side_wall.axis if side_wall.kind != 'board' else side_wall.board.axis
        
        A = np.array([a_back, -a_side]).T
        B = side_wall.center - back_wall.center
        try:
            t, u = np.linalg.solve(A, B)
            corner_inner = back_wall.center + t * a_back
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Target center for the big box (flush in corner).
        w = box_big.length
        target_xy = corner_inner + (w/2) * n_back + (w/2) * n_side
        s.note(msg=f"Target XY: {target_xy}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        r.open(0.0)
        push_z = 0.02 # 2 cm height, below the box's top (3-3.8 cm)
        offset = (box_big.length / 2) + 0.005
        
        # Push sequence: first against back wall, then against side wall, then final.
        push_dirs = [n_back, n_side, n_back] # We move in -n_back, -n_side, etc.
        
        for n_push in push_dirs:
            sc_curr = see(r)
            b_curr = sc_curr.get(box_big)
            if b_curr is None:
                return s.fail('perception')
            
            # Pusher TCP position: box_center + offset * n_push
            p_start = b_curr.center + offset * n_push
            p_end = target_xy + offset * n_push
            
            # Motion: approach -> descend -> push -> lift
            r.move_line(np.r_[p_start, 0.06], topdown_R(0), 1.0)
            r.move_line(np.r_[p_start, push_z], topdown_R(0), 1.0)
            r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
            r.lift(0.06, topdown_R(0), 1.0)
            
        r.open(0.08)

    # 4. Action: Stack the small box on top of the big box.
    with step(r, 'stack_small_box') as s:
        sc_final = see(r)
        box_big_f = sc_final.get(box_big)
        box_small_f = sc_final.get(box_small)
        
        if box_big_f is None or box_small_f is None:
            return s.fail('perception')
        
        # Place small box on top of big box.
        dest = place_on(box_big_f, box_small_f)
        
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
