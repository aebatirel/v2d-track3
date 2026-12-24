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

        # Identify small box: It is the smallest part in the scene.
        box_small = min(all_parts, key=lambda p: p.length)
        
        # Identify big box: It's a square-ish part (~11cm).
        # In the simulation, it might be seen as a 'block' or a 'tray'.
        box_big = None
        for p in all_parts:
            if p == box_small:
                continue
            # Big box is ~10.5-12 cm square. Check if both length and width are in that range.
            if 0.09 < p.length < 0.14 and 0.09 < p.width < 0.14:
                box_big = p
                break
        
        # Fallback: if no clear square, take the largest part that isn't the wall.
        # Since walls are typically longer than the big box, we check for size.
        if box_big is None:
            others = [p for p in all_parts if p != box_small]
            # The big box is the one with length closest to 0.11m.
            box_big = min(others, key=lambda p: abs(p.length - 0.11))

        # Walls: everything else.
        walls = [p for p in all_parts if p != box_small and p != box_big]
        if len(walls) < 2:
            return s.fail('perception')

        s.note(msg=f"Big box: {box_big.id}, Small box: {box_small.id}, Walls: {[w.id for w in walls]}")

    # 2. Geometry: Analyze fence and target corner.
    with step(r, 'analyze_fence') as s:
        def get_wall_data(wall):
            # Get the centerline and long axis of the wall.
            p = wall.center
            if wall.kind == 'board':
                axis = wall.board.axis
            elif wall.box:
                axis = wall.box.u
            else:
                axis = wall.axis
            return p, axis

        p1, v1 = get_wall_data(walls[0])
        p2, v2 = get_wall_data(walls[1])
        
        # Intersection of two lines: P1 + t*v1 = P2 + u*v2
        # t*v1 - u*v2 = P2 - P1
        A = np.array([v1, -v2]).T
        B = p2 - p1
        try:
            res = np.linalg.solve(A, B)
            t = res[0]
            corner_xy = p1 + t * v1
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Inner normals: point from the wall towards the big box.
        def get_inner_normal(wall, target_pt):
            # Normal is perpendicular to the axis.
            axis = wall.axis if wall.kind != 'board' else wall.board.axis
            n = np.array([-axis[1], axis[0]])
            if np.dot(n, target_pt - wall.center) < 0:
                n = -n
            return n

        n1 = get_inner_normal(walls[0], box_big.center)
        n2 = get_inner_normal(walls[1], box_big.center)
        
        # Target center for the big box (half-width from each wall).
        w_big = box_big.length
        target_xy = corner_xy + (w_big / 2) * n1 + (w_big / 2) * n2
        
        s.note(msg=f"Target XY: {target_xy}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        # Use closed gripper as a pusher.
        r.open(0.0) 
        push_z = 0.02 # Pushing below the top of the box (3-3.8 cm).
        
        # To ensure it's flush and aligned, push in two steps:
        # 1. Push against the first wall.
        # 2. Push against the second wall.
        # This helps align the box with the walls.
        
        push_normals = [n1, n2]
        for n_push in push_normals:
            sc_curr = see(r)
            b_curr = sc_curr.get(box_big)
            if b_curr is None:
                return s.fail('perception')
            
            # Start position: center of the box opposite to the push direction.
            # End position: corresponding point when box is at target.
            # We add a small margin to the pusher position to ensure it's fully flush.
            margin = 0.02
            p_start = b_curr.center - (w_big / 2 + margin) * n_push
            p_end = target_xy - (w_big / 2 + margin) * n_push
            
            # Move sequence for push.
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
        
        # Place small box on top of the big box.
        dest = place_on(box_big_f, box_small_f)
        
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

