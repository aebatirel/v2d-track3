from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    """
    r.home()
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
            
        # The fence is an L-shape. The back wall is roughly furthest from the base.
        # The corner C is one of the endpoints of the back wall.
        P_fence = np.concatenate([p.P for p in fence_parts])[:, :2]
        
        # Find the point furthest from the base (this is likely the corner or back wall end)
        dists = np.linalg.norm(P_fence, axis=1)
        C = P_fence[np.argmax(dists)]
        
        # Normal to back wall pointing into the corner (roughly towards the base)
        n_B = -C / np.linalg.norm(C)
        
        # Find the side wall axis v_S by looking for fence points that are not on the back wall
        # The back wall points are roughly at the same distance from the base.
        # The side wall points vary in distance.
        max_d = np.max(dists)
        side_pts = P_fence[dists < max_d - 0.01]
        if len(side_pts) == 0:
            return s.fail('perception')
            
        # Find a point on the side wall to define the axis
        S_pt = side_pts[0]
        v_S = (S_pt - C) / np.linalg.norm(S_pt - C)
        
        # The normal n_S to the side wall pointing away from the fence.
        # Candidates: perpendicular to v_S.
        cand1 = np.r_[-v_S[1], v_S[0]]
        cand2 = np.r_[v_S[1], -v_S[0]]
        
        # Check which candidate points away from the fence points.
        # We check if the distance from C + eps*n to the fence is larger than C - eps*n.
        eps = 0.05
        d_cand1 = np.min(np.linalg.norm(P_fence - (C + eps * cand1), axis=1))
        d_cand2 = np.min(np.linalg.norm(P_fence - (C + eps * cand2), axis=1))
        n_S = cand1 if d_cand1 > d_cand2 else cand2
        
        # Target center for the big box (flush in corner)
        W = big_box.length
        c_target = C + (W/2) * n_B + (W/2) * n_S

    # --- Pushing the Big Box ---
    # Use closed gripper as a pusher
    r.open(0.0)
    # Push height: Big box is 3-3.8cm tall. Push at 2cm.
    push_z = 0.02
    
    with step(r, 'push_big_box') as s1:
        # Push direction from current position to target center
        b_start = big_box.center
        push_dir = c_target - b_start
        push_dir /= np.linalg.norm(push_dir)
        
        # Start point behind the box, end point just past the target center
        # to ensure it's pressed firmly against both walls.
        start_push = b_start - 0.10 * push_dir
        end_push = c_target - 0.02 * push_dir
        
        # Sequence: Approach -> Push -> Retreat
        r.move_line(np.r_[start_push, push_z + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[start_push, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[end_push, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[end_push, push_z + 0.05], topdown_R(0), 1.0)
        r.home()

    # --- Placing the Small Box ---
    with step(r, 'stack_small_box') as s2:
        # Look again to update positions
        sc_final = see(r)
        # The big box is the one now near c_target
        base = sc_final.find('block', near=c_target)
        # Small box is the other block (not the base and not the fence)
        # We use the original small_box id to be safe.
        small = sc_final.get(small_box)
        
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
