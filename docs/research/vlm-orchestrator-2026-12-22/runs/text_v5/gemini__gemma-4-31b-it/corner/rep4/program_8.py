from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide for the gripper, so it is pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # Identify candidates for the small box, big box, and fence.
        # They are likely detected as 'block' or 'tray'.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')

        # 1. Small box is the smallest candidate.
        small_box = min(candidates, key=lambda p: p.length)
        
        # 2. Distinguish big box from fence.
        others = [p for p in candidates if p != small_box]
        # Big box is square (~11cm), fence is generally larger/longer.
        # We find the one closest to the target size (approx 0.11m).
        big_box = min(others, key=lambda p: abs(p.length - 0.11))
        
        # The remaining one is the fence.
        fence = [p for p in others if p != big_box][0]

        # Identify the outer corner C_out of the fence (furthest from the base).
        # Use the bounding box corners of the fence for a cleaner corner point.
        if fence.box:
            C_out_xy = max(fence.box.corners, key=lambda p: np.linalg.norm(p))
        else:
            P_fence = np.array(fence.P)[:, :2]
            C_out_xy = P_fence[np.argmax(np.linalg.norm(P_fence, axis=1))]
        
        # Fence axes (long wall and short wall).
        v_long = fence.axis
        v_short = fence.normal
        
        # Determine signs to move from C_out towards the inside of the fence (towards the base).
        # The goal center should be closer to the base than the outer corner.
        sign_long = -np.sign(np.dot(v_long, C_out_xy))
        sign_short = -np.sign(np.dot(v_short, C_out_xy))
        
        S = big_box.length
        # The target center: 1cm for wall thickness + half the box size.
        p_goal = C_out_xy + sign_long * (0.01 + S/2.0) * v_long + sign_short * (0.01 + S/2.0) * v_short
        
        # Push height: slightly below mid-height to prevent tipping (big box is 3-4cm tall).
        z_push = 0.015

    with step(r, 'push_big_box') as s:
        # Close gripper to use the TCP as a solid pusher.
        r.open(0.0)
        
        def perform_push(current_center, push_dir):
            # Contact point on the side opposite to the push direction.
            tcp_start = current_center - (S / 2.0) * push_dir
            # Push a sufficient distance to ensure it hits the wall.
            dist = 0.12 
            tcp_end = tcp_start + dist * push_dir
            
            # Approach, push, and back off.
            # Using topdown_R(0) as a generic orientation for the TCP.
            r.move_line(np.r_[tcp_start - 0.03 * push_dir, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end, z_push], topdown_R(0), T=2.0)
            r.move_line(np.r_[tcp_start - 0.03 * push_dir, z_push], topdown_R(0), T=1.0)

        # Strategy: Push against the long wall, then against the short wall to square it in the corner.
        # Push 1: Towards long wall.
        dir_long = sign_long * v_long
        perform_push(np.array(big_box.center), dir_long)
        
        # Look again to update big box position.
        sc_u = see(r)
        # The big box may be detected as a block or tray.
        big_box_u = sc_u.find('block', near=p_goal) or sc_u.find('tray', near=p_goal)
        if big_box_u is None:
            big_box_u = sc_u.find('block', near=big_box.center) or sc_u.find('tray', near=big_box.center)
        
        if big_box_u:
            # Push 2: Towards short wall.
            dir_short = sign_short * v_short
            perform_push(np.array(big_box_u.center), dir_short)
        
        r.home()

    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Identify big box in the corner and the small box.
        big_box_f = sc_final.find('block', near=p_goal) or sc_final.find('tray', near=p_goal)
        
        # The small box is the smallest block.
        blocks = sc_final.all('block')
        small_box_f = None
        if blocks:
            # Filter out the big box if it's in the list.
            candidates_small = [b for b in blocks if b != big_box_f]
            if candidates_small:
                small_box_f = min(candidates_small, key=lambda p: p.length)
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        # Place small box on top of the big box.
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

ACTION: TEST
