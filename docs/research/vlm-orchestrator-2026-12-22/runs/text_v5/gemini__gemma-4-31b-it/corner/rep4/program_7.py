from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be gripped, so it is pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # Identify candidates for the small box, big box, and fence.
        # The big box and fence are usually seen as 'tray' or 'block'.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')

        # 1. Small box is the smallest candidate.
        small_box = min(candidates, key=lambda p: p.length)
        
        # 2. Distinguish big box from fence.
        # Big box is square (~11cm), fence is L-shaped and generally longer.
        others = [p for p in candidates if p != small_box]
        # Big box should be more square than the fence.
        big_box = min(others, key=lambda p: abs(p.length - p.width))
        
        # The remaining one is the fence.
        fence = [p for p in others if p != big_box][0]

        # Identify the inner corner C of the fence.
        # The fence walls run from the inner corner C towards the base.
        # Therefore, C is the point of the fence furthest from the base.
        P_fence = np.array(fence.P)
        norms = np.linalg.norm(P_fence, axis=1)
        C = P_fence[np.argmax(norms)]
        
        S = big_box.length
        sx, sy = np.sign(C[0]), np.sign(C[1])
        
        # The target center for the big box is flush against both walls.
        p_goal = C - (S / 2.0) * np.array([sx, sy])
        
        # Push height: mid-height of big box (3-4cm) to avoid tipping.
        z_push = 0.018

    with step(r, 'push_big_box') as s:
        # Close gripper to use the TCP as a pusher.
        r.open(0.0)
        
        def perform_push(current_center, push_dir):
            # To push the box in direction push_dir, the TCP must be on the opposite side.
            # contact_point = center - (S/2) * push_dir
            tcp_start = current_center - (S / 2.0) * push_dir
            
            # Calculate how far to push: till the leading edge hits the wall.
            # Leading edge is center + (S/2) * push_dir.
            # Wall is at C (approx).
            # Distance to move is approx (C - leading_edge) dot push_dir.
            # We push a bit extra to ensure it is flush.
            dist = 0.10 
            tcp_end = tcp_start + dist * push_dir
            
            # approach, push, and back off
            r.move_line(np.r_[tcp_start - 0.03 * push_dir, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end, z_push], topdown_R(0), T=2.0)
            r.move_line(np.r_[tcp_start - 0.03 * push_dir, z_push], topdown_R(0), T=1.0)

        # Strategy: Push in X, then Push in Y.
        # Push 1: Towards back wall (direction sx, 0).
        perform_push(np.array(big_box.center), np.array([sx, 0]))
        
        # Update position.
        sc_u = see(r)
        # The big box might change kind (tray -> block) or ID. Find by proximity to goal.
        big_box_u = sc_u.find('block', near=p_goal) or sc_u.find('tray', near=p_goal)
        if big_box_u is None:
            # Fallback to the one nearest to the previous center.
            big_box_u = sc_u.find('block', near=big_box.center) or sc_u.find('tray', near=big_box.center)
        
        if big_box_u:
            # Push 2: Towards side wall (direction 0, sy).
            perform_push(np.array(big_box_u.center), np.array([0, sy]))
        
        r.home()

    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Find big box (now in corner) and small box.
        big_box_f = sc_final.find('block', near=p_goal) or sc_final.find('tray', near=p_goal)
        # Small box is the smallest block.
        blocks = sc_final.all('block')
        small_box_f = None
        if blocks:
            small_box_f = min(blocks, key=lambda p: p.length)
            # Ensure we aren't picking the big box.
            if small_box_f == big_box_f:
                # If only one block, it might be the big box; search for other candidates.
                small_box_f = None 
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        # Create a Place on top of the big box.
        dest = place_on(big_box_f, small_box_f)
        
        # Pick the small box.
        held, why = pick_for(r, small_box_f, dest)
        if held is None:
            return s.fail(why)
            
        # Put the small box on the big box.
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

# The action line should follow the block.
