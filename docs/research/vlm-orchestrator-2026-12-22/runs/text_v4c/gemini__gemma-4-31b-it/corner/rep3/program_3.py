from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    
    Strategy:
    1. Identify the big box (large, wide), small box (small), and fence walls (large, thin).
    2. Find the corner intersection of the two walls.
    3. Calculate the target center for the big box (flush against both walls).
    4. Push the big box diagonally from behind into the corner using the closed gripper.
    5. Re-scan to get the final position of the big box.
    6. Pick the small box and place it on top of the big box.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # Fence walls, big box, and small box might be perceived as 'block', 'tray', or 'board'.
        all_candidates = sc.all('block') + sc.all('tray') + sc.all('board')
        
        # Big box and walls are "long" (> 8cm).
        longs = [p for p in all_candidates if p.length and p.length > 0.08]
        if len(longs) < 2:
            return s.fail('perception')
        
        # Big box is the one with the largest width among long parts.
        bb = max(longs, key=lambda p: p.width if p.width else 0)
        # Walls are the other long parts.
        walls = [p for p in longs if p != bb]
        if len(walls) < 2:
            return s.fail('perception')
        
        # Small box is the one that is NOT long.
        sb = None
        for p in all_candidates:
            if p != bb and (p not in walls) and (p.length is None or p.length < 0.06):
                sb = p
                break
        if sb is None:
            return s.fail('perception')
        
        # Identify the back wall (wb) - faces the base within 12 degrees.
        wb = None
        best_dot = -1
        for w in walls:
            # Normals are handled such that the wall face is perpendicular to the normal.
            # We want the normal that points generally towards the base (opposite to radial).
            n_test = w.normal if np.dot(w.normal, -radial(w.center)) > 0 else -w.normal
            dot = np.dot(n_test, -radial(w.center))
            if dot > best_dot:
                best_dot = dot
                wb = w
        
        if wb is None:
            return s.fail('perception')
        
        # Side wall (ws) is the other one.
        ws = next((w for w in walls if w != wb), None)
        if ws is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # 1. Find the corner intersection C of the two walls.
        # Line 1: P = wb.center + t * wb.axis
        # Line 2: P = ws.center + s * ws.axis
        dx = ws.center[0] - wb.center[0]
        dy = ws.center[1] - wb.center[1]
        # Solve t * wb.axis - s * ws.axis = [dx, dy]
        # t * wb.ax - s * ws.ax = dx
        # t * wb.ay - s * ws.ay = dy
        det = -wb.axis[0] * ws.axis[1] + wb.axis[1] * ws.axis[0]
        if abs(det) < 1e-4:
            return s.fail('perception')
        
        t = (dx * (-ws.axis[1]) - dy * (-ws.axis[0])) / det
        C = wb.center + t * wb.axis
        
        # 2. Find normals pointing into the corner area (where the box is).
        n_wb = wb.normal if np.dot(wb.normal, bb.center - C) > 0 else -wb.normal
        n_ws = ws.normal if np.dot(ws.normal, bb.center - C) > 0 else -ws.normal
        
        # 3. Target center of big box (L/2 offset from both walls).
        L = bb.length
        B_target = C + (L / 2) * n_wb + (L / 2) * n_ws
        
        # 4. Push vector (from current center to target center).
        diff = B_target - bb.center
        dist = np.linalg.norm(diff)
        u = diff / dist if dist > 1e-4 else (n_wb + n_ws) / np.sqrt(2)

    with step(r, 'push_box') as s:
        # To push the box into the corner and align it, we use the closed gripper.
        # We start behind the box and push slightly beyond the target to ensure it's flush.
        L = bb.length
        margin = L / 2 + 0.03
        p_start_xy = bb.center - margin * u
        p_end_xy = B_target - (margin + 0.02) * u
        
        # Push height: the big box is 3.0-3.8 cm. 2.0 cm is a safe push height.
        p_start = [p_start_xy[0], p_start_xy[1], 0.02]
        p_end = [p_end_xy[0], p_end_xy[1], 0.02]
        
        r.open(0.08)
        r.move_line(p_start, topdown_R(0), 1.0)
        r.open(0) # Close gripper to use as a pusher
        r.move_line(p_end, topdown_R(0), 2.5)
        r.open(0.08)
        r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to get the final position of the big box.
        sc = see(r)
        all_candidates = sc.all('block') + sc.all('tray') + sc.all('board')
        longs = [p for p in all_candidates if p.length and p.length > 0.08]
        if not longs:
            return s.fail('perception')
        
        # Big box is still the largest/widest among long parts.
        bb_final = max(longs, key=lambda p: p.width if p.width else 0)
        
        # Small box is the one that isn't long.
        sb_final = None
        for p in all_candidates:
            if p != bb_final and (p not in longs) and (p.length is None or p.length < 0.06):
                sb_final = p
                break
        if sb_final is None:
            return s.fail('perception')
            
        # Place the small box on top of the big box.
        dest = place_on(bb_final, sb_final)
        
        # Pick the small box for the defined destination.
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        # Put the small box on the big box.
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None
