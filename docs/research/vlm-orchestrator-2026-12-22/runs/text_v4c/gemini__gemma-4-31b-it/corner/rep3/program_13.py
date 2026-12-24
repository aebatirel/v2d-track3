from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Detect BB, SB, and Fence using the camera.
    2. Determine the corner (back wall and side wall) from the fence points.
    3. Calculate the target center for the BB to be flush against both walls.
    4. Push the BB into the corner at a low height to avoid tipping.
    5. Re-scan to find the final BB position and place the SB on top.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        
        # BB: square tray (~11cm)
        bb = None
        for p in all_parts:
            if p.kind == 'tray':
                l, w = p.length if p.length else 0, p.width if p.width else 0
                if 0.09 < l < 0.14 and 0.09 < w < 0.14:
                    bb = p
                    break
        
        # SB: small block (~3cm)
        sb = None
        for p in all_parts:
            if p.kind == 'block':
                l = p.length if p.length else 0
                if 0.02 < l < 0.05:
                    sb = p
                    break
        
        # Fence: other trays
        fence_parts = [p for p in all_parts if p.kind == 'tray' and p is not bb]
        
        if bb is None or sb is None or not fence_parts:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Combine all fence points to find the boundary
        P_F = np.concatenate([np.array(p.P) for p in fence_parts])
        
        # Back wall is roughly constant x at the furthest extent
        x_back = np.max(P_F[:, 0])
        
        # Side wall is identified by points not on the back wall
        P_side = P_F[P_F[:, 0] < x_back - 0.02]
        if len(P_side) < 10:
            return s.fail('perception')
            
        y_side = np.median(P_side[:, 1])
        
        # BB dimensions and wall thickness (1cm)
        L = bb.length if bb.length else 0.11
        t = 0.01 
        
        # Target center: flush against walls (t is wall thickness, L/2 is distance to center)
        x_target = x_back - (t + L/2)
        
        # Side wall can be left or right relative to BB
        if y_side > bb.center[1]:
            y_target = y_side - (t + L/2)
        else:
            y_target = y_side + (t + L/2)
            
        B_target = np.array([x_target, y_target])
        
    with step(r, 'push_box') as s:
        B_curr = np.array(bb.center)
        diff = B_target - B_curr
        dist = np.linalg.norm(diff)
        
        if dist < 0.01:
            r.home()
        else:
            u_push = diff / dist
            # Push height: very low to prevent tipping (BB is 3.0-3.8 cm tall)
            push_z = 0.015
            
            # Start slightly behind the box, push slightly past the target
            margin = 0.05
            p_start_xy = B_curr - margin * u_push
            p_end_xy = B_target + 0.02 * u_push
            
            # Execution: use closed gripper as a plunger
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0.0) 
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.0)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to update BB position and check SB
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Find BB (the tray in the corner)
        bb_final = None
        for p in all_parts2:
            if p.kind == 'tray':
                l, w = p.length if p.length else 0, p.width if p.width else 0
                if 0.09 < l < 0.15 and 0.09 < w < 0.15:
                    bb_final = p
                    break
        
        if bb_final is None:
            # Fallback to largest part
            if all_parts2:
                bb_final = max(all_parts2, key=lambda p: p.length if p.length else 0)
            else:
                return s.fail('perception')
            
        # Find SB (the small block)
        sb_final = None
        for p in all_parts2:
            if p.kind == 'block' and 0.02 < (p.length if p.length else 0) < 0.06:
                sb_final = p
                break
        
        if sb_final is None:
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

