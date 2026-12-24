from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    
    Strategy:
    1. Identify the big box, small box, and the two fence walls.
    2. Determine the corner of the fence and the target position for the big box.
    3. Use the closed gripper to push the big box diagonally into the corner,
       which aligns it flush against both walls.
    4. Pick the small box and place it on top of the aligned big box.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # The big box is the largest block; the small box is the other one.
        blocks.sort(key=lambda b: b.length if b.length else 0, reverse=True)
        bb = blocks[0]
        sb = blocks[1]
        
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        # Identify the back wall (wb) and side wall (ws).
        # The back wall faces the arm's base within 12 degrees, 
        # so its normal is roughly aligned with the base-to-wall vector.
        wb = None
        best_dot = -1
        for b in boards:
            # Determine normal that points generally towards the base
            n_test = b.normal if np.dot(b.normal, -b.center) > 0 else -b.normal
            # Dot product with the unit vector from board to base
            dot = abs(np.dot(n_test, -radial(b.center)))
            if dot > best_dot:
                best_dot = dot
                wb = b
        
        if wb is None:
            return s.fail('perception')
        
        # The side wall is the other board.
        ws = None
        for b in boards:
            if b != wb:
                ws = b
                break
        
        if ws is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # The corner C is the endpoint of the back wall nearest the side wall.
        e1 = wb.center + (wb.length / 2) * wb.axis
        e2 = wb.center - (wb.length / 2) * wb.axis
        C = e1 if np.linalg.norm(e1 - ws.center) < np.linalg.norm(e2 - ws.center) else e2
        
        # Find inward normals n_wb and n_ws that point away from the walls into the workspace.
        # n_wb should point roughly towards the base.
        n_wb = wb.normal if np.dot(wb.normal, -C) > 0 else -wb.normal
        # n_ws is perpendicular to n_wb and points away from the side wall.
        n_ws = ws.normal if np.dot(ws.normal, n_wb) > 0 else -ws.normal
        
        # Target center of the big box (L/2 offset from each wall).
        L = bb.length
        B_target = C + (L / 2 + 0.005) * n_wb + (L / 2 + 0.005) * n_ws
        
        # Diagonal push direction (from outside towards the corner).
        n_diag = (n_wb + n_ws) / np.sqrt(2)

    with step(r, 'push_box') as s:
        # Push the big box diagonally into the corner.
        r.open()
        # Starting point: slightly behind the box along the diagonal.
        p_start = bb.center + (L / 2 + 0.02) * n_diag
        # End point: pushing the box well into the corner.
        p_end = B_target + (L / 2 - 0.10) * n_diag
        
        # Move TCP to push height (z=0.02 m).
        p_start_z = [p_start[0], p_start[1], 0.02]
        p_end_z = [p_end[0], p_end[1], 0.02]
        
        r.move_line(p_start_z, topdown_R(0), 1.0)
        r.close()
        r.move_line(p_end_z, topdown_R(0), 2.0)
        r.open()
        r.home()

    with step(r, 'place_small_box') as s:
        # Update scene to get final positions of the boxes.
        sc = see(r)
        bb_final = sc.find('block') # Largest
        sb_final = sc.find('block', exclude=[bb_final])
        if bb_final is None or sb_final is None:
            return s.fail('perception')
            
        # Define the destination: on top of the big box.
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

