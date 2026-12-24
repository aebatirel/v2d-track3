from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls, 
    and put a small box on top of it.
    The big box is too wide to be picked up, so it must be pushed.
    """

    # 1. Perception: Identify boxes and fence.
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Small box is the smallest part.
        box_small = min(all_parts, key=lambda p: p.length)
        
        # Big box is roughly 11cm square.
        box_big = None
        for p in all_parts:
            if p == box_small:
                continue
            # The big box is square and ~11cm. We use a wider range to be safe.
            if 0.08 < p.length < 0.15 and 0.08 < p.width < 0.15:
                box_big = p
                break
        
        # If no square is found, pick the part that is roughly the right size.
        if box_big is None:
            others = [p for p in all_parts if p != box_small]
            box_big = min(others, key=lambda p: abs(p.length - 0.11))

        # The fence is the remaining part.
        fence = None
        for p in all_parts:
            if p != box_small and p != box_big:
                fence = p
                break
        
        if fence is None:
            return s.fail('perception')

        s.note(msg=f"Big box: {box_big.id}, Small box: {box_small.id}, Fence: {fence.id}")

    # 2. Geometry: Find the inner corner of the L-shaped fence.
    with step(r, 'analyze_fence') as s:
        # The fence is an L-shape. Its points P form two perpendicular lines.
        # We find the corner (C1, C2) by finding the most common x and y coordinates.
        P = fence.P
        x_coords = [p[0] for p in P]
        y_coords = [p[1] for p in P]
        
        # Simple histogram to find the axes of the L
        def find_peak(coords, bin_size=0.005):
            bins = np.arange(min(coords), max(coords) + bin_size, bin_size)
            counts, bin_edges = np.histogram(coords, bins=bins)
            return bin_edges[np.argmax(counts)] + bin_size / 2
        
        c1 = find_peak(x_coords)
        c2 = find_peak(y_coords)
        
        corner_xy = np.array([c1, c2])
        
        # Target center for the big box is half-width from each wall.
        # We determine the sign based on the big box's current position.
        w_big = box_big.length
        sign_x = np.sign(box_big.center[0] - c1)
        sign_y = np.sign(box_big.center[1] - c2)
        
        target_xy = corner_xy + sign_x * (w_big / 2) + sign_y * (w_big / 2)
        
        s.note(msg=f"Corner: {corner_xy}, Target: {target_xy}")

    # 3. Action: Push the big box into the corner.
    with step(r, 'push_big_box') as s:
        # Use the closed gripper as a pusher.
        r.open(0.0) 
        push_z = 0.02  # Push below the top of the box (3.0-3.8 cm).
        
        # We push the box in two steps to align it flush against both walls.
        # Normal vectors for the two walls.
        n_x = np.array([sign_x * -1, 0])
        n_y = np.array([0, sign_y * -1])
        
        # Push sequence: move to start, push to target, lift.
        # To be robust, we push slightly past the target to ensure it is flush.
        push_margin = 0.03
        
        # Push along X then along Y
        for n_push in [n_x, n_y]:
            sc_curr = see(r)
            b_curr = sc_curr.get(box_big)
            if b_curr is None:
                return s.fail('perception')
            
            # The pusher position is opposite to the push direction.
            # We want to push the center of the box.
            p_start = b_curr.center - n_push * (w_big / 2 + push_margin)
            # Target pusher position (pushing it into the wall).
            # If n_push is the push direction, p_end is where the pusher ends.
            p_end = target_xy - n_push * (w_big / 2 + push_margin)
            
            # 1. Approach
            r.move_line(np.r_[p_start, 0.06], topdown_R(0), 1.0)
            # 2. Descend to push height
            r.move_line(np.r_[p_start, push_z], topdown_R(0), 1.0)
            # 3. Push
            r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
            # 4. Lift
            r.lift(0.06, topdown_R(0), 1.0)
            
        r.open(0.08)

    # 4. Action: Stack the small box on top of the big box.
    with step(r, 'stack_small_box') as s:
        sc_final = see(r)
        box_big_f = sc_final.get(box_big)
        box_small_f = sc_final.get(box_small)
        
        if box_big_f is None or box_small_f is None:
            return s.fail('perception')
        
        # Target: Small box on top of the big box.
        dest = place_on(box_big_f, box_small_f)
        
        held, why = pick_for(r, box_small_f, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

