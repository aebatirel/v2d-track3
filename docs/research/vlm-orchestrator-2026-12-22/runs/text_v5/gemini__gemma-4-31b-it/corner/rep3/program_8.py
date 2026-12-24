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
        # Fence is L-shaped. Find the two main fence blocks.
        if len(fence_parts) < 2:
            # If the fence is seen as one part, we use the points.
            P_fence = np.concatenate([p.P for p in fence_parts])[:, :2]
            # The corner is roughly the point that is most central to the L-shape.
            # For simplicity, since the side wall runs towards the base,
            # the corner C is the endpoint of the back wall furthest from the base.
            # Let's find the point furthest from the base as a heuristic for C.
            dists = np.linalg.norm(P_fence, axis=1)
            C = P_fence[np.argmax(dists)]
        else:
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

        # Normals: nB (back wall normal into pocket), nS (side wall normal into pocket)
        # The back wall faces the arm's base. So nB points towards the base.
        nB = -C / np.linalg.norm(C)
        
        # The side wall is perpendicular to the back wall.
        # nS is perpendicular to nB and points into the pocket.
        # The pocket is the area where the big box starts.
        cand_nS = np.r_[-nB[1], nB[0]]
        if np.dot(cand_nS, (big_box.center - C)) < 0:
            nS = -cand_nS
        else:
            nS = cand_nS
            
        # Target center for the big box (flush in corner)
        W = big_box.length
        c_target = C + (W/2) * nB + (W/2) * nS

    # 2. Pushing the Big Box
    # Strategy: Push it first against the back wall, then against the side wall
    # to ensure it is flush and square.
    r.open(0.0)
    push_z = 0.02
    
    with step(r, 'push_big_box') as s1:
        b_start = big_box.center
        
        # Push 1: Towards back wall (direction -nB)
        # Start behind the box, push until it hits the back wall.
        push_dir1 = -nB
        start1 = b_start - 0.05 * push_dir1
        # Target is the position flush against back wall, centered on the pocket
        target1 = c_target - 0.02 * nB # slightly over-push
        
        # Simple direct push to target 1
        v_push1 = target1 - start1
        unit_push1 = v_push1 / np.linalg.norm(v_push1)
        
        r.move_line(np.r_[start1, push_z + 0.02], topdown_R(0), 1.0)
        r.move_line(np.r_[start1, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[target1, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[target1, push_z + 0.02], topdown_R(0), 1.0)

        # Push 2: Along back wall towards side wall (direction -nS)
        # Start from the current position and push into the corner.
        push_dir2 = -nS
        start2 = target1 - 0.05 * push_dir2
        target2 = c_target - 0.02 * nS # slightly over-push
        
        r.move_line(np.r_[start2, push_z + 0.02], topdown_R(0), 1.0)
        r.move_line(np.r_[start2, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[target2, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[target2, push_z + 0.02], topdown_R(0), 1.0)
        r.home()

    # 3. Placing the Small Box
    with step(r, 'stack_small_box') as s2:
        sc_final = see(r)
        # Update identities of parts
        base = sc_final.find('block', near=c_target)
        small = sc_final.get(small_box)
        
        if base is None or small is None:
            # Fallback: try to find the small box by size
            all_blocks_final = sc_final.all('block')
            for b in all_blocks_final:
                if 0.02 < b.length < 0.05:
                    small = b
                    break
            if base is None:
                # Try to find the largest block for the base
                if all_blocks_final:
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
