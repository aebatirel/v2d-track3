from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Identify BB: The tray that is roughly square (length ~ width ~ 11cm).
    2. Identify SB: The smallest block (~3cm).
    3. Identify Fence: The remaining tray part(s).
    4. Find the corner:
       - The back wall is the fence part furthest from the arm base (max X).
       - The side wall is the part perpendicular to the back wall (median Y of points not on the back wall).
    5. Calculate target center: BB must be flush against both walls (1cm thick).
    6. Push BB: Use the closed gripper to push BB from its current position to the target.
    7. Final Step: Re-scan to locate BB and place SB on top.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        
        # Identify BB: square tray (~11cm)
        bb = None
        for p in all_parts:
            if p.kind == 'tray':
                l, w = p.length if p.length else 0, p.width if p.width else 0
                if 0.09 < l < 0.14 and 0.09 < w < 0.14:
                    bb = p
                    break
        
        # Identify SB: small block (~3cm)
        sb = None
        for p in all_parts:
            if p.kind == 'block':
                l = p.length if p.length else 0
                if 0.02 < l < 0.05:
                    sb = p
                    break
        
        # Fence: everything else that's a tray
        fence_parts = [p for p in all_parts if p.kind == 'tray' and p is not bb]
        
        if bb is None or sb is None or not fence_parts:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Gather all points from the fence parts
        P_F = np.concatenate([np.array(p.P) for p in fence_parts])
        
        # The back wall is the most distant wall from the base (max x)
        x_back = np.max(P_F[:, 0])
        
        # The side wall's points are those not on the back wall
        # Use a buffer to avoid including points from the back wall thickness
        P_side = P_F[P_F[:, 0] < x_back - 0.02]
        
        if len(P_side) < 10:
            return s.fail('perception')
            
        # Median Y of the side wall points identifies the side wall position
        y_side = np.median(P_side[:, 1])
        
        # BB size and wall thickness
        L = bb.length if bb.length else 0.11
        t = 0.01 # 1cm wall thickness
        
        # Target BB center: flush against back wall (x) and side wall (y)
        # Ref point for target is the center of the box
        x_target = x_back - (t/2 + L/2)
        
        # Decide if side wall is on the left or right based on BB's current center
        if y_side > bb.center[1]:
            # Side wall is on the right, box center must be to the left of the wall
            y_target = y_side - (t/2 + L/2)
        else:
            # Side wall is on the left, box center must be to the right of the wall
            y_target = y_side + (t/2 + L/2)
            
        B_target = np.array([x_target, y_target])
        
    with step(r, 'push_box') as s:
        B_curr = np.array(bb.center)
        diff = B_target - B_curr
        dist = np.linalg.norm(diff)
        
        if dist < 0.01:
            # Already in place, just home the arm
            r.home()
        else:
            u_push = diff / dist
            # Push height: 2cm is safe as long as we don't hit the side wall
            # and the end point doesn't enter the back wall.
            push_z = 0.02
            
            # Positioning the pusher (closed gripper) behind the box
            margin = 0.06
            p_start_xy = B_curr - margin * u_push
            # Push slightly past the target to ensure it's seated flush
            p_end_xy = B_target + 0.01 * u_push
            
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0.0) # Use jaws as a pusher
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.0)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to find the new position of the BB for placement
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Identify the big box (largest tray)
        bb_final = None
        for p in all_parts2:
            if p.kind == 'tray':
                l, w = p.length if p.length else 0, p.width if p.width else 0
                if 0.09 < l < 0.15 and 0.09 < w < 0.15:
                    bb_final = p
                    break
        if bb_final is None:
            # Fallback: take the largest part seen
            if all_parts2:
                bb_final = max(all_parts2, key=lambda p: p.length if p.length else 0)
            
        # Identify the small box (block)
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

