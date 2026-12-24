from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Identify the big box (BB), small box (SB), and the fence.
    2. Determine the L-shaped fence's geometry and find the inner corner C.
    3. Calculate the target position for the BB to be flush in the corner.
    4. Push the BB towards the target using a low, centered push to avoid tipping.
    5. Scan again for the final BB position and stack the SB on top.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # BB is a tray or block, roughly 11cm square.
        bb = None
        for p in all_parts:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if (p.kind == 'tray' or p.kind == 'block') and 0.09 < l < 0.14:
                if abs(l - w) < 0.04:
                    bb = p
                    break
        
        # Fence is likely a 'tray' (the L-shape) and is the largest overall.
        fence = None
        for p in all_parts:
            if p is not bb and (p.length if p.length else 0) > 0.15:
                fence = p
                break
        
        # SB is the smallest 'block'.
        sb = None
        for p in all_parts:
            if p is not bb and p is not fence:
                if sb is None or (p.length if p.length else 0) < (sb.length if sb.length else 1.0):
                    sb = p
                    
        if bb is None or sb is None or fence is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Fence overall extent and axis
        u_back = np.array(fence.axis)
        # Side wall direction is perpendicular to back wall
        u_side_cand1 = np.array([u_back[1], -u_back[0]])
        u_side_cand2 = np.array([-u_back[1], u_back[0]])
        
        # The corner C is one of the corners of the fence's bounding box.
        # The BB is located in the room, so the inner corner is the one closest to the BB.
        # Bounding box half-lengths
        hl_back = fence.length / 2
        hl_side = fence.width / 2
        
        # Try candidates for the inner corner C.
        # For an L-shape, the inner corner is one of the bounding box corners.
        B_curr = np.array(bb.center)
        C_best = None
        min_dist = float('inf')
        
        for s_back in [-1, 1]:
            for s_side in [-1, 1]:
                # We don't know which u_side is which, but the bounding box handles it.
                C_cand = np.array(fence.center) + s_back * hl_back * u_back + s_side * hl_side * u_side_cand1
                dist = np.linalg.norm(C_cand - B_curr)
                if dist < min_dist:
                    min_dist = dist
                    C_best = C_cand

        # Now define room normals n_back, n_side relative to C_best.
        # The back wall is the line {C_best + t*u_back}. 
        # Project B_curr onto it to find n_back.
        vec_cb = B_curr - C_best
        proj_back = np.dot(vec_cb, u_back) * u_back
        n_back = vec_cb - proj_back
        n_back /= np.linalg.norm(n_back)
        
        # The side wall is the line {C_best + t*u_side}.
        # u_side is perpendicular to u_back.
        u_side = np.array([u_back[1], -u_back[0]])
        if np.dot(u_side, vec_cb - np.dot(vec_cb, u_back)*u_back) < 0:
            u_side = -u_side
            
        proj_side = np.dot(vec_cb, u_side) * u_side
        n_side = vec_cb - proj_side
        n_side /= np.linalg.norm(n_side)
        
        # Target BB center (flush against walls). Wall thickness ~1cm.
        L = bb.length if bb.length else 0.11
        # We add a small offset (0.005) to account for wall thickness and ease of fit.
        B_target = C_best + (L/2 + 0.005) * n_back + (L/2 + 0.005) * n_side
        
    with step(r, 'push_box') as s:
        B_curr = np.array(bb.center)
        diff = B_target - B_curr
        dist = np.linalg.norm(diff)
        
        if dist < 0.01:
            r.home()
        else:
            u = diff / dist
            # Push height: BB is 3-4cm tall. Push at 1.2cm to avoid tipping.
            push_z = 0.012
            
            # Position the gripper just behind the BB.
            # BB is ~11cm square. Center to edge is ~5.5cm.
            # Start 7cm behind the center to ensure we have a good grip on the back.
            margin = 0.07
            p_start_xy = B_curr - margin * u
            # Push to target, extending slightly beyond to ensure flushness.
            p_end_xy = B_target + 0.01 * u
            
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0.0) # Use closed jaws as pusher
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.5)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to find BB and SB.
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Identify BB (the largest square-ish part).
        bb_final = None
        for p in all_parts2:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if (p.kind == 'tray' or p.kind == 'block') and 0.09 < l < 0.15:
                bb_final = p
                break
        if bb_final is None:
            bb_final = max(all_parts2, key=lambda p: p.width if p.width else 0)
            
        # Identify SB (the smallest block).
        sb_final = None
        for p in all_parts2:
            if p is not bb_final:
                if sb_final is None or (p.length if p.length else 0) < (sb_final.length if sb_final.length else 1.0):
                    sb_final = p
        
        if bb_final is None or sb_final is None:
            return s.fail('perception')
            
        # Place SB on top of BB.
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

