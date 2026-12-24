from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Identify the BB, SB, and the L-shaped fence using size and shape.
    2. Use PCA on the fence points to find the directions of the two walls.
    3. Compute the intersection of the wall center-lines to find the corner.
    4. Calculate the target center for the BB to be flush against the inner faces of both walls.
    5. Push the BB diagonally into the corner.
    6. Re-scan to find the final BB position and place the SB on top.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Big box (BB) is roughly 11cm square.
        bb = None
        for p in all_parts:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if 0.09 < l < 0.14 and abs(l - w) < 0.04:
                bb = p
                break
        
        # Small box (SB) is a cube around 3.0-3.6 cm.
        sb = None
        for p in all_parts:
            if p is bb: continue
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if 0.02 < l < 0.05 and abs(l - w) < 0.02:
                sb = p
                break
        
        # Fence is everything else.
        fence_parts = [p for p in all_parts if p is not bb and p is not sb]
        if not fence_parts:
            return s.fail('perception')
        
        if bb is None or sb is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Combine all fence points
        P_F = np.concatenate([np.array(p.P) for p in fence_parts])
        C_F = np.mean(P_F, axis=0)
        centered = P_F - C_F
        cov = np.cov(centered.T)
        evals, evecs = np.linalg.eigh(cov)
        # e1, e2 are the principal axes of the fence (wall directions)
        e1, e2 = evecs[:, 1], evecs[:, 0]
        
        # Separate points into two wall clusters
        dist1 = np.abs(centered @ e2)
        dist2 = np.abs(centered @ e1)
        wall1_pts = P_F[dist1 < dist2]
        wall2_pts = P_F[dist2 < dist1]
        
        if len(wall1_pts) < 10 or len(wall2_pts) < 10:
            return s.fail('perception')
            
        # Line fit: P = mean_pt + t * axis
        m1 = np.mean(wall1_pts, axis=0)
        m2 = np.mean(wall2_pts, axis=0)
        
        # Intersection of m1 + t*e1 and m2 + s*e2
        # m1.x + t*e1.x = m2.x + s*e2.x
        # m1.y + t*e1.y = m2.y + s*e2.y
        A = np.array([e1, -e2]).T
        B = m2 - m1
        try:
            t_s = np.linalg.solve(A, B)
            P_corner = m1 + t_s[0] * e1
        except np.linalg.LinAlgError:
            return s.fail('perception')

        # Normals to the walls pointing into the room
        B_curr_arr = np.array(bb.center)
        n1 = np.array([-e1[1], e1[0]])
        if np.dot(n1, B_curr_arr - P_corner) < 0:
            n1 = -n1
            
        n2 = np.array([-e2[1], e2[0]])
        if np.dot(n2, B_curr_arr - P_corner) < 0:
            n2 = -n2
        
        # Target BB center: P_corner + (L/2 + thickness/2)*n1 + (L/2 + thickness/2)*n2
        # Wall thickness is 1cm, L is BB length.
        L = bb.length if bb.length else 0.11
        thickness = 0.01
        B_target = P_corner + (L/2 + thickness/2) * n1 + (L/2 + thickness/2) * n2
        
    with step(r, 'push_box') as s:
        B_curr_arr = np.array(bb.center)
        diff = B_target - B_curr_arr
        dist = np.linalg.norm(diff)
        
        if dist < 0.01:
            r.home()
        else:
            u = diff / dist
            # Push at 2cm height to avoid tipping (BB is 3-3.8cm tall)
            push_z = 0.02
            
            # Position gripper behind the BB
            margin = 0.07
            p_start_xy = B_curr_arr - margin * u
            # Push slightly past target to ensure it seats in the corner
            p_end_xy = B_target + 0.02 * u
            
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0.0) # Use closed jaws as a pusher
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.0)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to locate current positions
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Find BB (largest square-ish part)
        bb_final = None
        for p in all_parts2:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if 0.09 < l < 0.15 and abs(l - w) < 0.04:
                bb_final = p
                break
        if bb_final is None:
            bb_final = max(all_parts2, key=lambda p: (p.length if p.length else 0))
            
        # Find SB (smallest block)
        sb_final = None
        for p in all_parts2:
            if p is bb_final: continue
            l = p.length if p.length else 0
            if 0.02 < l < 0.05:
                sb_final = p
                break
        
        if bb_final is None or sb_final is None:
            return s.fail('perception')
            
        # Place SB on top of BB
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None
