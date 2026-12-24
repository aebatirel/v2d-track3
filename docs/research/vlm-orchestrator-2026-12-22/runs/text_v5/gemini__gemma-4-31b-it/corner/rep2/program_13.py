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

        # Small box: Smallest block
        blocks = [p for p in all_parts if p.kind == 'block']
        if not blocks:
            return s.fail('perception')
        box_small = min(blocks, key=lambda p: p.length)
        
        # Big box: Largest remaining block
        others = [p for p in all_parts if p != box_small]
        big_blocks = [p for p in others if p.kind == 'block']
        if not big_blocks:
            return s.fail('perception')
        box_big = max(big_blocks, key=lambda p: p.length)
        
        # Walls: Everything else (might be 'board' or 'block')
        walls = [p for p in others if p != box_big]
        if len(walls) < 2:
            return s.fail('perception')

        s.note(msg=f"Big box: {box_big.id}, Small box: {box_small.id}, Walls: {[w.id for w in walls]}")

    # 2. Geometry: Analyze fence and target corner.
    with step(r, 'analyze_fence') as s:
        # Helper to get the inner normal of a wall
        def get_inner_normal(wall, ref_pt):
            if wall.kind == 'board':
                n = wall.board.normal
            elif wall.box:
                # For a block wall, normal is perpendicular to the long axis
                n = np.array([-wall.axis[1], wall.axis[0]])
            else:
                n = np.array([-wall.axis[1], wall.axis[0]])
            
            # Inner normal points towards the target area (roughly towards the arm's base)
            if np.dot(n, ref_pt - wall.center) < 0:
                n = -n
            return n

        # The back wall's inner normal is most aligned with -radial(wall.center)
        # because it faces the arm's base.
        best_score = -1.0
        back_wall = None
        for w in walls:
            n_w = get_inner_normal(w, np.array([0, 0]))
            radial = w.center / (np.linalg.norm(w.center) + 1e-6)
            score = np.dot(n_w, -radial)
            if score > best_score:
                best_score = score
                back_wall = w
        
        side_wall = [w for w in walls if w != back_wall][0]
        
        n_back = get_inner_normal(back_wall, np.array([0, 0]))
        n_side = get_inner_normal(side_wall, box_big.center)
        
        # Intersection of the two wall centerlines
        a_back = back_wall.axis if back_wall.kind != 'board' else back_wall.board.axis
        a_side = side_wall.axis if side_wall.kind != 'board' else side_wall.board.axis
        
        # Solve for intersection: C_back + t*a_back = C_side + u*a_side
        A = np.array([a_back, -a_side]).T
        B = side_wall.center - back_wall.center
        try:
            t, _ = np.linalg.solve(A, B)
            corner_center = back_wall.center + t * a_back
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # The inner corner is offset by half the wall thickness (approx 0.005m)
        # The big box center when flush is (w/2) from each inner face.
        w_big = box_big.length
        # Inner corner relative to the centerlines
        inner_corner = corner_center + 0.005 * n_back + 0.005 * n_side
        target_xy = inner_corner + (w_big / 2) * n_back + (w_big / 2) * n_side
        
        s.note(msg=f"Target XY: {target_xy}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        # We push the box by closing the gripper and moving linearly.
        r.open(0.0) # Close gripper to act as a pusher
        push_z = 0.02 # 2 cm height, below the box's top (3-3.8 cm)
        
        # To align it, we push it towards the back wall, then towards the side wall, then finally.
        # We push from the opposite direction of the target.
        push_directions = [-n_back, -n_side, -n_back]
        
        for n_push in push_directions:
            sc_curr = see(r)
            b_curr = sc_curr.get(box_big)
            if b_curr is None:
                return s.fail('perception')
            
            # The pusher (TCP) should be at the center of the face opposite to the push direction.
            # To push in direction n_push, we place the TCP at current_center - (w/2)*n_push.
            # Wait, if n_push is the direction of movement, TCP is at center - (w/2)*n_push.
            # Example: Push in +X (n_push = [1,0]). TCP should be at center - [w/2, 0].
            p_start = b_curr.center - (w_big / 2) * n_push
            p_end = target_xy - (w_big / 2) * n_push
            
            # Motion sequence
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
        
        # Place small box on top of the now-cornered big box.
        # place_on defaults to the center of the base part.
        dest = place_on(box_big_f, box_small_f)
        
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

