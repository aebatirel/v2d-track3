from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Identify BB (square tray ~11cm), SB (block ~3cm), and Fence (other trays).
    2. Combine all points of the fence to identify the two perpendicular walls.
    3. Use the fact that the back wall is roughly parallel to the y-axis (faces the base).
    4. Calculate the intersection (corner) and target center for the BB to be flush.
    5. Push the BB diagonally into the corner using the closed gripper.
    6. Re-scan to locate the final BB position and place the SB on top.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        
        # Identify BB: tray with width close to length (roughly 11cm)
        bb = None
        for p in all_parts:
            if p.kind == 'tray':
                l = p.length if p.length else 0
                w = p.width if p.width else 0
                if 0.09 < l < 0.14 and 0.09 < w < 0.14:
                    bb = p
                    break
        
        # Identify SB: smallest block (roughly 3cm)
        sb = None
        for p in all_parts:
            if p.kind == 'block':
                l = p.length if p.length else 0
                if 0.02 < l < 0.05:
                    sb = p
                    break
        
        # Fence: any other tray
        fence_parts = [p for p in all_parts if p.kind == 'tray' and p is not bb]
        
        if bb is None or sb is None or not fence_parts:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Combine all fence points
        P_F = np.concatenate([np.array(p.P) for p in fence_parts])
        
        # The back wall is roughly square to arm reach (x = const)
        # Find the most common x values to identify the back wall
        x_vals = P_F[:, 0]
        hist, bins = np.histogram(x_vals, bins=30)
        x_back_bin = bins[np.argmax(hist)]
        
        # Points belonging to the back wall
        mask_back = np.abs(x_vals - x_back_bin) < 0.02
        pts_back = P_F[mask_back]
        
        # Points belonging to the side wall
        pts_side = P_F[~mask_back]
        
        if len(pts_back) < 10 or len(pts_side) < 10:
            return s.fail('perception')
            
        # Fit lines: center + t * axis
        m_back = np.mean(pts_back, axis=0)
        u_back = np.array([0.0, 1.0]) # Roughly vertical
        
        # Fit a better axis for back wall using PCA
        c_back = pts_back - m_back
        cov_back = np.cov(c_back.T)
        evals_b, evecs_b = np.linalg.eigh(cov_back)
        u_back = evecs_b[:, 1]
        
        # For side wall, use points that are NOT on the back wall
        m_side = np.mean(pts_side, axis=0)
        c_side = pts_side - m_side
        cov_side = np.cov(c_side.T)
        evals_s, evecs_s = np.linalg.eigh(cov_side)
        u_side = evecs_s[:, 1]
        
        # Find intersection of m_back + t*u_back and m_side + s*u_side
        A = np.array([u_back, -u_side]).T
        B = m_side - m_back
        try:
            t_s = np.linalg.solve(A, B)
            P_corner = m_back + t_s[0] * u_back
        except np.linalg.LinAlgError:
            return s.fail('perception')

        # Normals to walls pointing into the room (towards BB)
        B_curr_arr = np.array(bb.center)
        n_back = np.array([-u_back[1], u_back[0]])
        if np.dot(n_back, B_curr_arr - P_corner) < 0:
            n_back = -n_back
            
        n_side = np.array([-u_side[1], u_side[0]])
        if np.dot(n_side, B_curr_arr - P_corner) < 0:
            n_side = -n_side
        
        # Target BB center: P_corner + (L/2 + thickness/2)*n_back + (L/2 + thickness/2)*n_side
        # Wall thickness is 1cm, BB length L ~ 11cm
        L = bb.length if bb.length else 0.11
        thickness = 0.01
        B_target = P_corner + (L/2 + thickness/2) * n_back + (L/2 + thickness/2) * n_side
        
    with step(r, 'push_box') as s:
        B_curr_arr = np.array(bb.center)
        diff = B_target - B_curr_arr
        dist = np.linalg.norm(diff)
        
        if dist < 0.01:
            r.home()
        else:
            u_push = diff / dist
            # Push at 2cm height to avoid tipping
            push_z = 0.02
            
            # Position gripper behind the BB
            margin = 0.06
            p_start_xy = B_curr_arr - margin * u_push
            # Push slightly past target to ensure it seats
            p_end_xy = B_target + 0.015 * u_push
            
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0.0) # Closed jaws as pusher
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.0)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to find the new position of the big box
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Find BB (largest tray)
        bb_final = None
        for p in all_parts2:
            if p.kind == 'tray':
                l = p.length if p.length else 0
                w = p.width if p.width else 0
                if 0.09 < l < 0.15 and 0.09 < w < 0.15:
                    bb_final = p
                    break
        if bb_final is None:
            # Fallback to the largest part
            bb_final = max(all_parts2, key=lambda p: p.length if p.length else 0)
            
        # Find SB (block)
        sb_final = None
        for p in all_parts2:
            if p.kind == 'block' and 0.02 < (p.length if p.length else 0) < 0.05:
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

