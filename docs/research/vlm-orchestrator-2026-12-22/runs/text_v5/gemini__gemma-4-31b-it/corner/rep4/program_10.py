from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide for the gripper (10.5-12 cm), so it must be pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # Fence, big box, and small box will likely be detected as 'block' or 'tray'.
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
        
        # Collect all points of the fence to determine the corner geometry.
        P_fence_list = []
        for p in fence_parts:
            P_fence_list.extend(p.P)
        P_fence = np.array(P_fence_list)[:, :2]
        
        # The back wall faces the arm's base. Its normal is roughly the radial vector.
        # We estimate the general direction of the fence from the base.
        fence_mean = np.mean(P_fence, axis=0)
        n_back = fence_mean / np.linalg.norm(fence_mean)
        
        # The side wall is perpendicular to the back wall.
        # Possible side wall normals:
        n_side_pos = np.array([-n_back[1], n_back[0]])
        n_side_neg = -n_side_pos
        
        # Determine which side wall normal points toward the fence.
        # We check which one is closer to the fence points relative to the big box.
        dist_pos = np.min(np.linalg.norm(P_fence - (big_box.center + 0.1 * n_side_pos), axis=1))
        dist_neg = np.min(np.linalg.norm(P_fence - (big_box.center + 0.1 * n_side_neg), axis=1))
        n_side = n_side_pos if dist_pos < dist_neg else n_side_neg
        
        # Push height: mid-height of the big box (3-4 cm) to avoid tipping.
        z_push = 0.02

    with step(r, 'push_big_box') as s:
        # Close gripper to use the TCP as a solid pusher.
        r.open(0.0)
        
        # We push the big box in two stages: first to the back wall, then to the side wall.
        # Push 1: Towards the back wall.
        # The vector n_back points from base to fence.
        C1 = np.array(big_box.center)
        tcp_start1 = C1 - 0.08 * n_back
        tcp_end1 = C1 + 0.12 * n_back
        
        # Move into position, push, and move away.
        r.move_line(np.r_[tcp_start1 - 0.02 * n_back, z_push], topdown_R(0), T=1.0)
        r.move_line(np.r_[tcp_start1, z_push], topdown_R(0), T=0.5)
        r.move_line(np.r_[tcp_end1, z_push], topdown_R(0), T=2.0)
        r.move_line(np.r_[tcp_start1, z_push], topdown_R(0), T=1.0)
        
        # Look again to update big box position before the second push.
        sc_u = see(r)
        # Find the block closest to the previous center that isn't the small box.
        updated_big = None
        blocks_u = sc_u.all('block') + sc_u.all('tray')
        for p in blocks_u:
            if p.length > 0.08: # Filter out small box
                updated_big = p
                break
        
        if updated_big:
            # Push 2: Towards the side wall.
            C2 = np.array(updated_big.center)
            tcp_start2 = C2 - 0.08 * n_side
            tcp_end2 = C2 + 0.12 * n_side
            
            r.move_line(np.r_[tcp_start2 - 0.02 * n_side, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start2, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end2, z_push], topdown_R(0), T=2.0)
            r.move_line(np.r_[tcp_start2, z_push], topdown_R(0), T=1.0)
        
        r.home()

    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Re-identify parts in final look.
        final_candidates = sc_final.all('block') + sc_final.all('tray')
        if len(final_candidates) < 2:
            return s.fail('perception')
        
        # Big box is the larger one, small box is the smaller one.
        sorted_parts = sorted(final_candidates, key=lambda p: p.length)
        small_box_f = sorted_parts[0]
        big_box_f = sorted_parts[-1]
        
        # Place small box on top of the big box.
        # place_on ensures it is centered.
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

