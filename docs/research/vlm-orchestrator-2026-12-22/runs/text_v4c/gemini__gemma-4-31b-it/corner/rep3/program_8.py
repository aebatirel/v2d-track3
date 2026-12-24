from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Identify the big box (BB), small box (SB), and the fence.
    2. Determine the L-shaped fence's outer corner P_i from its bounding box and points.
    3. Calculate the target position B_target for the BB to be flush against the walls.
    4. Push the BB diagonally into the corner to ensure it aligns with both walls.
    5. Re-scan for the BB and stack the SB on top.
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
            if (p.kind == 'tray' or p.kind == 'block') and 0.09 < l < 0.14:
                if abs(l - w) < 0.04:
                    bb = p
                    break
        
        # Fence is the part with the largest bounding box, usually identified as a 'tray' or 'block'.
        fence = None
        for p in all_parts:
            if p is not bb and (p.length if p.length else 0) > 0.15:
                fence = p
                break
        if fence is None:
            # Fallback to the largest part overall
            fence = max([p for p in all_parts if p is not bb], key=lambda p: (p.length if p.length else 0))
        
        # Small box (SB) is the smallest remaining block.
        sb = None
        for p in all_parts:
            if p is not bb and p is not fence:
                if sb is None or (p.length if p.length else 0) < (sb.length if sb.length else 1.0):
                    sb = p
                    
        if bb is None or sb is None or fence is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Get bounding box of the fence using its points P
        P_fence = np.array(fence.P)
        x_min, y_min = np.min(P_fence[:, 0], axis=0), np.min(P_fence[:, 1], axis=0)
        x_max, y_max = np.max(P_fence[:, 0], axis=0), np.max(P_fence[:, 1], axis=0)
        
        B_curr = np.array(bb.center)
        L = bb.length if bb.length else 0.11
        
        # The outer corner P_i is one of the 4 bounding box corners.
        # The inner room's normals n1, n2 point away from the walls.
        corners = [
            ((x_min, y_min), (np.array([1, 0]), np.array([0, 1]))),
            ((x_max, y_min), (np.array([-1, 0]), np.array([0, 1]))),
            ((x_max, y_max), (np.array([-1, 0]), np.array([0, -1]))),
            ((x_min, y_max), (np.array([1, 0]), np.array([0, -1]))),
        ]
        
        P_outer = None
        n_back, n_side = None, None
        
        # Identify the corner P_i that puts the BB "inside" the L.
        for p_i, (n1, n2) in corners:
            p_i_arr = np.array(p_i)
            if np.dot(B_curr - p_i_arr, n1) > 0 and np.dot(B_curr - p_i_arr, n2) > 0:
                P_outer = p_i_arr
                n_back, n_side = n1, n2
                break
        
        if P_outer is None:
            return s.fail('perception')

        # Target BB center: flush against walls (thickness approx 1cm).
        # B_target = P_outer + (L/2 + thickness)*n_back + (L/2 + thickness)*n_side
        B_target = P_outer + (L/2 + 0.01) * n_back + (L/2 + 0.01) * n_side
        
    with step(r, 'push_box') as s:
        B_curr = np.array(bb.center)
        diff = B_target - B_curr
        dist = np.linalg.norm(diff)
        
        if dist < 0.01:
            r.home()
        else:
            u = diff / dist
            # Push height: BB is 3-4cm tall. Push at 1.5cm to avoid tipping.
            push_z = 0.015
            
            # Start behind the BB center.
            margin = 0.06
            p_start_xy = B_curr - margin * u
            # Push slightly past the target to ensure it hits the walls.
            p_end_xy = B_target + 0.01 * u
            
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0.0) # Use closed jaws as a flat pusher
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.5)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to find the final BB and SB positions.
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Find the big box again (largest square-ish part).
        bb_final = None
        for p in all_parts2:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if (p.kind == 'tray' or p.kind == 'block') and 0.09 < l < 0.15:
                bb_final = p
                break
        if bb_final is None:
            bb_final = max(all_parts2, key=lambda p: p.width if p.width else 0)
            
        # Find the small box again (smallest block).
        sb_final = None
        for p in all_parts2:
            if p is not bb_final:
                if sb_final is None or (p.length if p.length else 0) < (sb_final.length if sb_final.length else 1.0):
                    sb_final = p
        
        if bb_final is None or sb_final is None:
            return s.fail('perception')
            
        # Stack the small box on top of the big box.
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

ACTION: TEST
