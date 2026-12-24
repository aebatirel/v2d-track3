from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    
    Strategy:
    1. Identify the big box (BB), small box (SB), and the two fence walls (WB, WS).
    2. Find the corner intersection C of the two walls' center-lines.
    3. Calculate the target center B_target for the BB to be flush against both walls.
    4. Push the BB diagonally into the corner using the closed gripper to ensure alignment.
    5. Re-scan to get the updated position of the BB.
    6. Pick the SB and place it on top of the BB.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if not all_parts:
            return s.fail('perception')
        
        # Big box and walls are long (> 8cm).
        longs = [p for p in all_parts if p.length and p.length > 0.08]
        if len(longs) < 3:
            # Try to find them even if length perception is slightly off
            longs = [p for p in all_parts if (p.length and p.length > 0.05) or (p.width and p.width > 0.05)]
            if len(longs) < 3:
                return s.fail('perception')
        
        # BB is the one with the largest width among long parts (walls are only 1cm wide).
        bb = max(longs, key=lambda p: p.width if p.width else 0)
        
        # Walls are the other long parts.
        walls = [p for p in longs if p is not bb]
        if len(walls) < 2:
            return s.fail('perception')
        # We only need the two most "wall-like" (thinnest) long parts.
        walls = sorted(walls, key=lambda p: p.width if p.width else 1.0)[:2]
        
        # Small box is the one that's not long and not BB.
        sb = None
        for p in all_parts:
            if p is not bb and p not in walls:
                # Small box is a cube ~3.3cm.
                if (p.length is None or p.length < 0.06):
                    sb = p
                    break
        if sb is None:
            return s.fail('perception')
        
        # Identify the back wall (wb) - faces the arm's base (normal is roughly radial).
        wb = None
        best_dot = -1
        for w in walls:
            # Normal should point generally towards the BB.
            n_test = w.normal if np.dot(w.normal, bb.center - w.center) > 0 else -w.normal
            # The back wall normal should be roughly aligned with -radial(w.center).
            dot = np.dot(n_test, -radial(w.center))
            if dot > best_dot:
                best_dot = dot
                wb = w
        
        if wb is None:
            return s.fail('perception')
        
        # Side wall (ws) is the other one.
        ws = next((w for w in walls if w is not wb), None)
        if ws is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # 1. Find the corner intersection C of the two wall center-lines.
        # Line 1: P = wb.center + t * wb.axis
        # Line 2: P = ws.center + s * ws.axis
        # Solve: wb.center + t * wb.axis = ws.center + s * ws.axis
        # t * wb.axis - s * ws.axis = ws.center - wb.center
        dx = ws.center[0] - wb.center[0]
        dy = ws.center[1] - wb.center[1]
        
        # System:
        # t * wb.axis[0] - s * ws.axis[0] = dx
        # t * wb.axis[1] - s * ws.axis[1] = dy
        det = -wb.axis[0] * ws.axis[1] + wb.axis[1] * ws.axis[0]
        if abs(det) < 1e-4:
            return s.fail('perception')
        
        t = (dx * (-ws.axis[1]) - dy * (-ws.axis[0])) / det
        C = np.array(wb.center) + t * np.array(wb.axis)
        
        # 2. Find normals pointing into the corner area (towards where the box is).
        n_wb = np.array(wb.normal) if np.dot(wb.normal, bb.center - C) > 0 else -np.array(wb.normal)
        n_ws = np.array(ws.normal) if np.dot(ws.normal, bb.center - C) > 0 else -np.array(ws.normal)
        
        # 3. Target center of big box.
        # Dist from center-line to inner face is 0.005 (thickness 1cm).
        # Dist from inner face to BB center is L/2.
        L = bb.length if bb.length else 0.11
        B_target = C + (L / 2 + 0.005) * n_wb + (L / 2 + 0.005) * n_ws
        
        # 4. Push vector (from current center to target center).
        diff = B_target - np.array(bb.center)
        dist = np.linalg.norm(diff)
        u = diff / dist if dist > 1e-4 else (n_wb + n_ws) / np.sqrt(2)

    with step(r, 'push_box') as s:
        # Push the box into the corner using the closed gripper.
        # Push from behind the box's current center to behind the target center.
        margin = 0.06  # 6 cm behind center
        p_start_xy = np.array(bb.center) - margin * u
        # Push slightly past the target to ensure it is flush against both walls.
        p_end_xy = B_target - (margin - 0.02) * u 
        
        # Push height: box is 3.0-3.8 cm. 2.0 cm is safe.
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
        all_candidates = sc.all()
        longs = [p for p in all_candidates if (p.length and p.length > 0.05) or (p.width and p.width > 0.05)]
        if not longs:
            return s.fail('perception')
        
        # BB is the widest long part.
        bb_final = max(longs, key=lambda p: p.width if p.width else 0)
        
        # SB is the one that isn't long.
        sb_final = None
        for p in all_candidates:
            if p is not bb_final and (p.length is None or p.length < 0.06):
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

