from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        all_blocks = sc.all('block')
        if len(all_blocks) < 2:
            return s.fail('perception')
            
        # Identify big and small boxes by size
        # Big box: 10.5-12 cm square; Small box: 3.0-3.6 cm cube
        big_box = None
        small_box = None
        
        for b in all_blocks:
            if 0.09 < b.length < 0.13:
                big_box = b
            elif 0.02 < b.length < 0.05:
                small_box = b
        
        if big_box is None or small_box is None:
            return s.fail('perception')
            
        # Identify the fence parts (everything that's not the two boxes)
        fence_parts = [p for p in all_blocks if p != big_box and p != small_box]
        if not fence_parts:
            return s.fail('perception')
            
        P_fence = np.concatenate([p.P for p in fence_parts])
        
        # Find the inner corner of the L-fence.
        # The back wall runs roughly square to the arm's reach (faces the base).
        # It's the furthest part of the fence from the base.
        dists = np.linalg.norm(P_fence[:, :2], axis=1)
        max_d = np.max(dists)
        
        # Points on the back wall are those with distance near max_d.
        back_wall_pts = P_fence[dists > max_d - 0.01][:, :2]
        if len(back_wall_pts) == 0:
            return s.fail('perception')
            
        # The inner corner is the point on the back wall that also starts the side wall.
        # The side wall runs from one end of the back wall towards the base.
        # So the corner is one of the ends of the back wall.
        # We look for the point on the back wall that has the most neighbors 
        # in a direction perpendicular to the back wall's axis.
        
        # Estimate back wall axis
        p_min = np.min(back_wall_pts, axis=0)
        p_max = np.max(back_wall_pts, axis=0)
        v_back = p_max - p_min
        v_back /= np.linalg.norm(v_back)
        
        # The two ends of the back wall are roughly p_min and p_max.
        # The corner is the one where a side wall extends towards the base.
        # Side wall direction is roughly -radial.
        c1 = p_min
        c2 = p_max
        
        # Check which end has points extending "towards the base" (perpendicular to v_back).
        # Normal to v_back
        n_back_est = np.r_[-v_back[1], v_back[0]]
        
        def count_side_pts(c, n):
            # Points that are near the line (c, n) and move in direction n
            diffs = P_fence[:, :2] - c
            proj_n = np.dot(diffs, n)
            proj_v = np.dot(diffs, v_back)
            return np.sum((proj_n > 0.01) & (np.abs(proj_v) < 0.02))

        # We test both ends and both normals to find the inner corner.
        scores = [
            (c1, n_back_est, count_side_pts(c1, n_back_est)),
            (c1, -n_back_est, count_side_pts(c1, -n_back_est)),
            (c2, n_back_est, count_side_pts(c2, n_back_est)),
            (c2, -n_back_est, count_side_pts(c2, -n_back_est)),
        ]
        c_inner, n_side, _ = max(scores, key=lambda x: x[2])
        
        # Normal to back wall pointing into the corner (towards the base)
        # Since back wall is further than the box, n_back should point roughly towards origin.
        n_back = - c_inner / np.linalg.norm(c_inner)
        
        # target center for the big box (width W)
        W = big_box.length
        c_target = c_inner + (W/2)*n_back + (W/2)*n_side

    # --- Pushing the Big Box ---
    # Use closed gripper as a pusher
    r.open(0.0)
    push_z = 0.02  # Big box height is 3-3.8cm, so 2cm is a good push height
    
    with step(r, 'push_big_box') as s1:
        # Push diagonally from the opposite side of the corner to align it.
        push_dir = (n_back + n_side) / np.linalg.norm(n_back + n_side)
        
        # Start point: behind the current box position, aiming for the corner
        # We start a bit far back to ensure we have a good push stroke
        start_push = c_target - 0.15 * push_dir
        end_push = c_target - 0.02 * push_dir
        
        # Approach
        r.move_line(np.r_[start_push, push_z + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[start_push, push_z], topdown_R(0), 0.5)
        # Push
        r.move_line(np.r_[end_push, push_z], topdown_R(0), 2.0)
        # Retreat
        r.move_line(np.r_[end_push, push_z + 0.05], topdown_R(0), 1.0)
        r.home()

    # --- Placing the Small Box ---
    with step(r, 'stack_small_box') as s2:
        sc_final = see(r)
        # Re-identify the boxes
        base = sc_final.find('block', near=c_target)
        small = sc_final.find('block', exclude=(base,))
        
        if base is None or small is None:
            return s2.fail('perception')
        
        # Put the small box on top of the big box
        dest = place_on(base, small)
        held, why = pick_for(r, small, dest)
        if held is None:
            return s2.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s2.fail(why)

    return None

ACTION: TEST
