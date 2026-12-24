from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked up; it must be pushed.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # The fence is the largest part (L-shape), big box is second, small box is third.
        sorted_parts = sorted(sc.parts, key=lambda p: p.length * p.width, reverse=True)
        fence = sorted_parts[0]
        big_box = sorted_parts[1]
        small_box = sorted_parts[2]
        
        # Identify big box width
        w_big = big_box.box.size[0] if big_box.box else big_box.length
        
        # --- Find the inner corner of the fence ---
        # Fence bounding box axes
        f_box = fence.box
        if f_box is None:
            return s.fail('perception')
        
        # The outer vertex is the corner of the bounding box furthest from the robot base.
        v_outer = max(f_box.corners, key=lambda p: np.linalg.norm(p))
        
        # Radial vector from base to fence center
        r_vec = f_box.center / np.linalg.norm(f_box.center)
        
        # Potential normals for walls (along bounding box axes)
        candidates = [f_box.u, -f_box.u, f_box.v, -f_box.v]
        
        # The back wall faces the arm's base, so its normal (pointing into the scene) 
        # should be roughly opposite to the radial vector.
        n_back = min(candidates, key=lambda n: np.linalg.norm(n - (-r_vec)))
        
        # The side wall normal is perpendicular to n_back and points into the scene.
        perps = [n for n in candidates if abs(np.dot(n, n_back)) < 1e-3]
        # We determine the correct normal by checking where the fence's points are relative to the outer corner.
        n_side = perps[0] if np.mean([np.dot(p, perps[0]) for p in fence.P]) > np.dot(v_outer, perps[0]) else perps[1]
        
        # Inner corner is 1cm (wall thickness) from the outer corner along both normals.
        p_inner = v_outer + 0.01 * n_back + 0.01 * n_side
        # Target center for the big box is half its width from the inner corner.
        c_target = p_inner + (w_big / 2) * n_back + (w_big / 2) * n_side

    # --- Pushing the Big Box ---
    # Use the closed gripper as a pusher.
    r.open(0.0)
    push_h = 0.02  # Push at 2cm height
    
    # 1. Push towards the back wall
    with step(r, 'push_back') as s1:
        # Starting pusher position: opposite side of the box relative to n_back.
        p_start = big_box.center - (w_big / 2) * n_back
        p_end = c_target - (w_big / 2) * n_back
        
        # Approach, descend, and push
        r.move_line(np.r_[p_start, push_h + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start, push_h], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end, push_h], topdown_R(0), 2.0)
        r.move_line(np.r_[p_end, push_h + 0.05], topdown_R(0), 1.0)

    # Re-perceive to update big box position for the second push.
    sc = see(r)
    big_box = sc.find('block', near=c_target) or sc.find('tray', near=c_target)
    if big_box is None:
        return 'perception'

    # 2. Push towards the side wall
    with step(r, 'push_side') as s2:
        p_start = big_box.center - (w_big / 2) * n_side
        p_end = c_target - (w_big / 2) * n_side
        
        r.move_line(np.r_[p_start, push_h + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start, push_h], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end, push_h], topdown_R(0), 2.0)
        r.move_line(np.r_[p_end, push_h + 0.05], topdown_R(0), 1.0)

    # --- Stacking the Small Box ---
    with step(r, 'stacking') as s3:
        sc = see(r)
        # Use the big box as the base.
        base = sc.find('block', near=c_target) or sc.find('tray', near=c_target)
        small = sc.find('block', exclude=(base,))
        if base is None or small is None:
            return s3.fail('perception')
        
        # Place small box on top of the big box.
        dest = place_on(base, small)
        held, why = pick_for(r, small, dest)
        if held is None:
            return s3.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s3.fail(why)

    return None

ACTION: TEST
