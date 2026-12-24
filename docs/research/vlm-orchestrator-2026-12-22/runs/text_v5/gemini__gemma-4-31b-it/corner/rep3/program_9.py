from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    """
    r.home()
    
    # 1. Perception: Identify the boxes and the fence
    with step(r, 'perception') as s:
        sc = see(r)
        all_blocks = sc.all('block')
        if len(all_blocks) < 3:
            return s.fail('perception')
            
        # Big box: 10.5-12 cm square; Small box: 3.0-3.6 cm cube
        big_box = None
        small_box = None
        fence_parts = []
        
        for b in all_blocks:
            if 0.10 < b.length < 0.13:
                big_box = b
            elif 0.02 < b.length < 0.05:
                small_box = b
            else:
                fence_parts.append(b)
        
        if big_box is None or small_box is None or not fence_parts:
            return s.fail('perception')
            
        # Identify the corner C and normals nB, nS of the fence
        if len(fence_parts) >= 2:
            # Find the two most significant blocks of the fence
            f1, f2 = fence_parts[0], fence_parts[1]
            # Find closest points between the two fence blocks to locate the corner
            p1_best, p2_best = None, None
            min_dist = float('inf')
            for p1 in f1.P[:, :2]:
                for p2 in f2.P[:, :2]:
                    d = np.linalg.norm(p1 - p2)
                    if d < min_dist:
                        min_dist = d
                        p1_best, p2_best = p1, p2
            C = (p1_best + p2_best) / 2.0
            
            # Identify back wall (the one more perpendicular to the base-C vector)
            v_base_C = C / np.linalg.norm(C)
            dot1 = abs(np.dot(f1.axis, v_base_C))
            dot2 = abs(np.dot(f2.axis, v_base_C))
            
            # The back wall is the one whose axis is more perpendicular to the base-C vector
            # (i.e., its dot product with v_base_C is smaller).
            if dot1 < dot2:
                back_wall, side_wall = f1, f2
            else:
                back_wall, side_wall = f2, f1
        else:
            # Fallback if fence seen as one part
            P_fence = np.concatenate([p.P for p in fence_parts])[:, :2]
            dists = np.linalg.norm(P_fence, axis=1)
            C = P_fence[np.argmax(dists)]
            # Heuristic for normals if only one part is seen
            nB = -C / np.linalg.norm(C)
            nS = np.r_[-nB[1], nB[0]]
            if np.dot(nS, (big_box.center - C)) < 0:
                nS = -nS
            W = big_box.length
            c_target = C + (W/2) * nB + (W/2) * nS
            # we will skip the complex normal calculation below if this happens

        if len(fence_parts) >= 2:
            # Normals: nB (back wall normal into pocket), nS (side wall normal into pocket)
            # aB is back wall axis. nB is perpendicular to it.
            aB = back_wall.axis
            nB_cand = np.r_[-aB[1], aB[0]]
            # nB should point from the wall towards the big box
            if np.dot(nB_cand, (big_box.center - C)) < 0:
                nB = -nB_cand
            else:
                nB = nB_cand
                
            # nS is perpendicular to aS (side wall axis) and points towards the big box
            aS = side_wall.axis
            nS_cand = np.r_[-aS[1], aS[0]]
            if np.dot(nS_cand, (big_box.center - C)) < 0:
                nS = -nS_cand
            else:
                nS = nS_cand
            
            # Target center for the big box (flush in corner)
            W = big_box.length
            c_target = C + (W/2) * nB + (W/2) * nS

    # 2. Pushing the Big Box
    # Push it first against the back wall, then along the back wall into the side wall
    r.open(0.08) # Open wide to avoid accidentally grabbing
    push_z = 0.02 # Push at a low height to prevent tipping
    
    with step(r, 'push_big_box') as s1:
        b_start = big_box.center
        
        # Push 1: Towards back wall
        # To push it against the back wall, we approach from the opposite side of nB
        push_dir1 = nB
        # Start point: slightly behind the box relative to the push direction
        start1 = b_start - 0.06 * push_dir1
        # Push to a point where the box is flush with the back wall, 
        # but still potentially far from the side wall.
        # We use c_target as the goal for the center.
        target1 = c_target + 0.02 * nS # slightly offset from corner to avoid jamming
        
        r.move_line(np.r_[start1, push_z + 0.02], topdown_R(0), 1.0)
        r.move_line(np.r_[start1, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[target1, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[target1, push_z + 0.02], topdown_R(0), 1.0)

        # Push 2: Along back wall towards side wall
        push_dir2 = nS
        start2 = target1 - 0.06 * push_dir2
        target2 = c_target # the final flush position
        
        r.move_line(np.r_[start2, push_z + 0.02], topdown_R(0), 1.0)
        r.move_line(np.r_[start2, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[target2, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[target2, push_z + 0.02], topdown_R(0), 1.0)
        r.home()

    # 3. Placing the Small Box
    with step(r, 'stack_small_box') as s2:
        sc_final = see(r)
        # Find the big box at its new position (the largest block near the target)
        base = sc_final.find('block', near=c_target)
        small = sc_final.get(small_box)
        
        if base is None or small is None:
            # Fallback to size-based search
            all_blocks_final = sc_final.all('block')
            for b in all_blocks_final:
                if 0.02 < b.length < 0.05:
                    small = b
                    break
            if base is None and all_blocks_final:
                base = all_blocks_final[0]
            
            if base is None or small is None:
                return s2.fail('perception')
        
        # Plan placement on top of the big box
        dest = place_on(base, small)
        held, why = pick_for(r, small, dest)
        if held is None:
            return s2.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s2.fail(why)

    return None

ACTION: TEST
