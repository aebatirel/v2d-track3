from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    
    Strategy:
    1. Identify the big box, small box, and the two fence walls.
    2. Calculate the corner and the target center for the big box.
    3. Push the big box diagonally into the corner using the closed gripper.
    4. Re-scan the scene to get updated positions.
    5. Pick the small box and place it on top of the big box.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # The big box is the larger block.
        blocks.sort(key=lambda b: b.length if b.length else 0, reverse=True)
        bb = blocks[0]
        sb = blocks[1]
        
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        # Identify the back wall (wb): it faces the arm's base within 12 degrees.
        wb = None
        best_dot = -1
        for b in boards:
            # Normal pointing generally towards the base.
            n_test = b.normal if np.dot(b.normal, -radial(b.center)) > 0 else -b.normal
            dot = np.dot(n_test, -radial(b.center))
            if dot > best_dot:
                best_dot = dot
                wb = b
        
        if wb is None:
            return s.fail('perception')
        
        # Identify the side wall (ws).
        ws = next((b for b in boards if b != wb), None)
        if ws is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Back wall normal pointing into the workspace.
        n_wb = wb.normal if np.dot(wb.normal, -radial(wb.center)) > 0 else -wb.normal
        
        # Corner C is the endpoint of the back wall nearest the side wall.
        e1 = wb.center + (wb.length / 2) * wb.axis
        e2 = wb.center - (wb.length / 2) * wb.axis
        C = e1 if np.linalg.norm(e1 - ws.center) < np.linalg.norm(e2 - ws.center) else e2
        
        # Side wall normal pointing into the workspace (away from the wall body).
        # It should point generally towards the big box's current position.
        n_ws = ws.normal if np.dot(ws.normal, bb.center - C) > 0 else -ws.normal
        
        # Target center of the big box (L/2 offset from each wall).
        L = bb.length
        B_target = C + (L / 2) * n_wb + (L / 2) * n_ws
        
        # Push direction (from current center to target center).
        diff = B_target - bb.center
        dist = np.linalg.norm(diff)
        if dist < 0.01:
            u = (n_wb + n_ws) / np.sqrt(2) # Default diagonal if already there
        else:
            u = diff / dist

    with step(r, 'push_box') as s:
        # Push the big box diagonally into the corner.
        # We position the TCP behind the box's center along the push vector.
        margin = L / 2 + 0.02
        p_start_xy = bb.center - margin * u
        # Push slightly beyond the target to ensure it's flush.
        p_end_xy = B_target - (margin + 0.02) * u
        
        # Move TCP to push height (z=0.02 m, safe for a ~3cm box).
        p_start = [p_start_xy[0], p_start_xy[1], 0.02]
        p_end = [p_end_xy[0], p_end_xy[1], 0.02]
        
        r.open(0.08)
        r.move_line(p_start, topdown_R(0), 1.0)
        r.open(0) # Close gripper to act as a pusher
        r.move_line(p_end, topdown_R(0), 2.0)
        r.open(0.08)
        r.home()

    with step(r, 'place_small_box') as s:
        # Update scene to get the final position of the big box.
        sc = see(r)
        # Big box is the largest block.
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        blocks.sort(key=lambda b: b.length if b.length else 0, reverse=True)
        bb_final = blocks[0]
        sb_final = blocks[1]
            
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

