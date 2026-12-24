from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    
    Strategy:
    1. Identify the big box (BB), small box (SB), and the fence.
    2. Use the fence's geometry (potentially seen as one tray) and points P to find the inner corner C.
    3. Calculate the target center for the BB to be flush against both walls.
    4. Push the BB into the corner using the closed gripper.
    5. Pick the SB and place it on top of the BB.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            # In case the robot is seen or something is missed
            if len(all_parts) < 2:
                return s.fail('perception')
        
        # Identifying parts based on dimensions and kind
        # BB is usually a square tray
        trays = sc.all('tray')
        blocks = sc.all('block')
        
        bb = None
        for t in trays:
            if t.length and t.width and abs(t.length - t.width) < 0.05:
                bb = t
                break
        
        # If BB not found as tray, it might be the largest block
        if bb is None:
            all_objs = sorted(all_parts, key=lambda p: (p.length if p.length else 0) * (p.width if p.width else 0), reverse=True)
            bb = all_objs[0]
            
        # SB is the smallest object
        sb = None
        for p in all_parts:
            if p is not bb:
                if sb is None or (p.length if p.length else 0) < (sb.length if sb.length else 1.0):
                    sb = p
        
        # Fence is the remaining object
        fence = None
        for p in all_parts:
            if p is not bb and p is not sb:
                fence = p
                break
                
        if bb is None or sb is None or fence is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Use fence's tray properties to start. The fence is likely seen as one L-shaped tray.
        # The longer side of the tray usually represents the back wall.
        wb_axis = np.array(fence.axis)
        wb_normal = np.array(fence.normal)
        
        # Ensure wb_normal points towards the BB
        if np.dot(wb_normal, np.array(bb.center) - np.array(fence.center)) < 0:
            wb_normal = -wb_normal
            
        # The back wall is the long side. The corner C is at one of the ends.
        E1 = np.array(fence.center) + (fence.length / 2) * wb_axis
        E2 = np.array(fence.center) - (fence.length / 2) * wb_axis
        
        # The side wall runs from C towards the base. 
        # We check which end E is more likely to be the corner C.
        # The side wall's direction should be approximately +/- wb_normal.
        def score_corner(E):
            rad = radial(E)
            # Side wall direction is approx -rad. It must be perpendicular to wb_axis.
            return max(abs(np.dot(-rad, wb_normal)), abs(np.dot(-rad, -wb_normal)))
        
        C = E1 if score_corner(E1) > score_corner(E2) else E2
        
        # The side wall runs towards the base. Its direction n_ws_wall = -radial(C).
        # The inner normal to the side wall (pointing into the room) n_ws is perpendicular to n_ws_wall.
        n_ws_wall = -radial(C)
        # n_ws must be perpendicular to n_ws_wall AND roughly aligned with wb_axis.
        n_ws = np.array([n_ws_wall[1], -n_ws_wall[0]])
        if np.dot(n_ws, wb_axis) < 0:
            n_ws = -n_ws
            
        # The inner normal to the back wall
        n_wb = wb_normal
        
        # BB Target: Flush against both walls. 
        # Corner C is the center-line of the fence wall.
        # BB center is (L/2 + wall_half_thickness) from each wall center-line.
        L = bb.length if bb.length else 0.11
        B_target = C + (L / 2 + 0.005) * n_wb + (L / 2 + 0.005) * n_ws
        
        # Push vector
        diff = B_target - np.array(bb.center)
        dist = np.linalg.norm(diff)
        u = diff / dist if dist > 1e-4 else (n_wb + n_ws) / np.sqrt(2)

    with step(r, 'push_box') as s:
        # Use closed gripper as a pusher.
        # Push from behind the current center to slightly past the target center.
        margin = 0.07
        p_start_xy = np.array(bb.center) - margin * u
        p_end_xy = B_target - (margin - 0.03) * u 
        
        p_start = [p_start_xy[0], p_start_xy[1], 0.02]
        p_end = [p_end_xy[0], p_end_xy[1], 0.02]
        
        r.open(0.08)
        r.move_line(p_start, topdown_R(0), 1.0)
        r.open(0) # Close gripper
        r.move_line(p_end, topdown_R(0), 2.0)
        r.open(0.08)
        r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to get the updated BB position for stacking
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Find BB again (square-ish)
        bb_final = None
        for p in all_parts2:
            if p.kind == 'tray' and p.length and p.width and abs(p.length - p.width) < 0.05:
                bb_final = p
                break
        if bb_final is None:
            # Fallback: find the widest object that isn't the SB
            bb_final = max(all_parts2, key=lambda p: (p.width if p.width else 0))
            
        # Find SB again
        sb_final = None
        for p in all_parts2:
            if p is not bb_final:
                if sb_final is None or (p.length if p.length else 0) < (sb_final.length if sb_final.length else 1.0):
                    sb_final = p
        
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

