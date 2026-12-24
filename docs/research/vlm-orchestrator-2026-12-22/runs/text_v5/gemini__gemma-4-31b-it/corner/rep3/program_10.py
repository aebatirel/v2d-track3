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
            
        # Big box: ~11 cm square; Small box: ~3 cm cube; Fence: thin blocks
        big_box = None
        small_box = None
        fence_parts = []
        
        # Sort blocks by size to distinguish them
        sorted_blocks = sorted(all_blocks, key=lambda b: b.length, reverse=True)
        
        # The largest is the big box
        big_box = sorted_blocks[0]
        # The smallest is the small box
        small_box = sorted_blocks[-1]
        # The others are the fence
        fence_parts = sorted_blocks[1:-1]
        
        if not fence_parts:
            return s.fail('perception')

        # Find the corner C where fence parts meet
        # We use the two most significant fence parts
        if len(fence_parts) >= 2:
            f1, f2 = fence_parts[0], fence_parts[1]
            # Approximate corner as the midpoint of the two closest points
            p1_best, p2_best = None, None
            min_dist = float('inf')
            # Use a sample of points to find the closest approach
            for p1 in f1.P[::10, :2]:
                for p2 in f2.P[::10, :2]:
                    d = np.linalg.norm(p1 - p2)
                    if d < min_dist:
                        min_dist = d
                        p1_best, p2_best = p1, p2
            C = (p1_best + p2_best) / 2.0
            
            # Distinguish back wall and side wall
            # The back wall faces the arm's base, so its normal is roughly -C/|C|
            v_base_C = C / np.linalg.norm(C)
            
            # a1, a2 are the axes of the fence parts
            dot1 = abs(np.dot(f1.axis, v_base_C))
            dot2 = abs(np.dot(f2.axis, v_base_C))
            
            # The back wall is the one whose axis is more perpendicular to the base-C vector
            if dot1 < dot2:
                back_wall, side_wall = f1, f2
            else:
                back_wall, side_wall = f2, f1
        else:
            # Fallback: if fence is one part, the corner is the most distant point from base
            P_fence = fence_parts[0].P[:, :2]
            C = P_fence[np.argmax(np.linalg.norm(P_fence, axis=1))]
            back_wall = side_wall = fence_parts[0]

        # Calculate target center for the big box (flush in corner)
        # nB_away: normal to back wall pointing away from it (roughly towards base)
        nB_away = -C / np.linalg.norm(C)
        
        # nS_away: normal to side wall pointing away from it
        # It must be perpendicular to nB_away
        nS_away_cand = np.r_[-nB_away[1], nB_away[0]]
        # Ensure it points away from the side wall's center
        if len(fence_parts) >= 2:
            if np.dot(nS_away_cand, side_wall.center - C) > 0:
                nS_away = -nS_away_cand
            else:
                nS_away = nS_away_cand
        else:
            nS_away = nS_away_cand
            
        W = big_box.length
        c_target = C + (W/2) * nB_away + (W/2) * nS_away

    # 2. Pushing the Big Box
    # We will perform a diagonal push towards the target center.
    # The big box is too wide to pick, so we push it using the open gripper.
    r.open(0.08)
    push_z = 0.02  # Push at 2cm height to avoid tipping and maintain stability
    
    with step(r, 'push_big_box') as s1:
        b_start = big_box.center
        v_push = (c_target - b_start) / np.linalg.norm(c_target - b_start)
        
        # Approach point: slightly behind the box relative to push direction
        # We use an offset to ensure the gripper is centered on the box's face
        offset = 0.05 
        p_start = b_start - offset * v_push
        p_end = c_target - offset * v_push
        
        # Execution of the push: lift, descend, push, lift
        r.move_line(np.r_[p_start, push_z + 0.02], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[p_end, push_z + 0.02], topdown_R(0), 1.0)
        r.home()

    # 3. Placing the Small Box
    with step(r, 'stack_small_box') as s2:
        sc_final = see(r)
        # Find the big box at its new position
        base = sc_final.find('block', near=c_target)
        # Find the small box (smallest block in the scene)
        small = None
        all_blocks_final = sc_final.all('block')
        if all_blocks_final:
            small = sorted(all_blocks_final, key=lambda b: b.length)[0]
        
        if base is None or small is None:
            return s2.fail('perception')
        
        # Plan placement on top of the big box
        # place_on defaults to centering on the base part's center
        dest = place_on(base, small)
        
        # Pick the small box for the destination
        held, why = pick_for(r, small, dest)
        if held is None:
            return s2.fail(why)
        
        # Put the small box on top of the big box
        why = put(r, held, dest)
        if why:
            return s2.fail(why)

    return None
