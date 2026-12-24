from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide for the gripper, so it is pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # The fence, big box, and small box will likely be detected as 'block' or 'tray'.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')

        # 1. Identify the small box (the smallest candidate).
        small_box = min(candidates, key=lambda p: p.length)
        
        # 2. Identify the big box (approximately 10.5-12 cm square).
        big_box = None
        for p in candidates:
            if p != small_box and 0.10 < p.length < 0.14:
                big_box = p
                break
        if big_box is None:
            return s.fail('perception')
        
        # 3. Identify the fence (the remaining parts).
        fence_parts = [p for p in candidates if p != small_box and p != big_box]
        if not fence_parts:
            return s.fail('perception')
        
        # Extract all points of the fence to find the inner corner.
        P_fence_list = []
        for p in fence_parts:
            P_fence_list.extend(p.P)
        P_fence = np.array(P_fence_list)[:, :2]
        
        # The point on the fence closest to the big box's starting center is a good reference
        # for the inner side of the fence.
        C = P_fence[np.argmin(np.linalg.norm(P_fence - big_box.center, axis=1))]
        
        # Determine push directions towards the fence.
        # Back wall is roughly square to reach, side wall is perpendicular.
        dir_back = np.array([np.sign(C[0] - big_box.center[0]), 0])
        dir_side = np.array([0, np.sign(C[1] - big_box.center[1])])
        
        # Push height: mid-height of the big box (3-4 cm) to avoid tipping.
        z_push = 0.02

    with step(r, 'push_big_box') as s:
        # Close gripper to use the TCP as a solid pusher.
        r.open(0.0)
        
        def perform_push(current_center, push_dir):
            # Start TCP slightly outside the box face.
            # Big box is ~11cm, so face is ~5.5cm from center.
            S = big_box.length if 'big_box' in locals() else 0.11
            tcp_start = current_center - 0.07 * push_dir
            # Push far enough to ensure it hits the fence wall.
            tcp_end = tcp_start + 0.20 * push_dir
            
            # Simple push motion.
            r.move_line(np.r_[tcp_start - 0.02 * push_dir, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end, z_push], topdown_R(0), T=2.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=1.0)

        # Step 1: Push towards the back wall.
        perform_push(np.array(big_box.center), dir_back)
        
        # Look again to update big box position before the second push.
        sc_u = see(r)
        big_box_u = sc_u.find('block', near=big_box.center) or sc_u.find('tray', near=big_box.center)
        if big_box_u:
            # Step 2: Push towards the side wall.
            # We update the starting point based on the new center.
            # Re-calculate tcp_start based on updated center to ensure contact.
            S = big_box_u.length
            dir_side_vec = dir_side
            tcp_start_u = np.array(big_box_u.center) - 0.07 * dir_side_vec
            tcp_end_u = tcp_start_u + 0.20 * dir_side_vec
            
            r.move_line(np.r_[tcp_start_u - 0.02 * dir_side_vec, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start_u, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end_u, z_push], topdown_R(0), T=2.0)
            r.move_line(np.r_[tcp_start_u, z_push], topdown_R(0), T=1.0)
        
        r.home()

    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # The big box should now be in the corner.
        big_box_f = sc_final.find('block', near=C) or sc_final.find('tray', near=C)
        
        # Find the small box again.
        blocks_f = sc_final.all('block')
        small_box_f = None
        if blocks_f:
            candidates_small = [b for b in blocks_f if b != big_box_f]
            if candidates_small:
                small_box_f = min(candidates_small, key=lambda p: p.length)
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        # Place small box on top of the big box.
        dest = place_on(big_box_f, small_box_f)
        
        # Pick and put.
        held, why = pick_for(r, small_box_f, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST

