from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Put a cube and a cylinder into a shape-sorter box.
    
    The box has a round hole (for the cylinder) and a square hole (for the cube).
    The cube must be aligned with the box's axes to fit.
    
    Strategy:
    1. Perceive the box, cylinder, and cube.
    2. Use the cylinder to identify which hole is the round one.
    3. Insert the cylinder.
    4. Re-perceive the box (in case it moved).
    5. Insert the cube into the square hole with alignment.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # The box is the largest block (~14cm).
        box = max(blocks, key=lambda b: b.length if b.length else 0)
        others = [b for b in blocks if b != box]
        
        # The cylinder is larger than the cube (diameter 3.6-4.0 vs edge 3.0-3.4).
        # We use radius (half the width) as a proxy for size.
        cyl = max(others, key=lambda b: b.radius if b.radius else 0)
        cube = min(others, key=lambda b: b.radius if b.radius else 0)
        
        if not box or not cyl or not cube:
            return s.fail('perception')
        
        s.note(box=box.center, cyl=cyl.center, cube=cube.center)

    # Box geometry constants
    B_center = box.center
    B_axis = box.axis
    B_top = box.top
    B_length = box.length if box.length else 0.14
    
    # Hole centers are in the middle of each half along the long axis
    H1 = B_center + (B_length / 4.0) * B_axis
    H2 = B_center - (B_length / 4.0) * B_axis
    
    # 1. Identify the round hole using the cylinder.
    with step(r, 'identify_and_insert_cylinder') as s:
        # Plan to pick cylinder for H1
        dest_h1 = place_at(H1, z=B_top - 0.01)
        held, why = pick_for(r, cyl, dest_h1)
        if held is None:
            return s.fail(why)
        
        # Move to hover above H1
        hover_h1 = place_at(H1, z=B_top + 0.02)
        r.move_line(held.tcp_for(hover_h1), topdown_R(held.plan.az), T=1.0)
        
        # Attempt compliant insertion into H1. 
        # If it is the round hole, it will seat. If it's the square hole, it will stay on top.
        # r.insert returns (seated, offset, worst, searches)
        seated, offset, worst, searches = r.insert(
            H1, 
            B_top + 0.02, 
            B_top - 0.01, 
            T=2.0, 
            R=topdown_R(held.plan.az), 
            search_axis=B_axis
        )
        
        if seated:
            # H1 is the round hole.
            s.note(hole_type='H1_round')
            let_go(r, held)
            h_cyl, h_cube = H1, H2
        else:
            # H1 is the square hole, so H2 must be the round one.
            s.note(hole_type='H2_round')
            # Lift and move to H2
            r.lift(0.05, topdown_R(held.plan.az), T=0.5)
            
            # Put the cylinder into H2 (the round hole)
            dest_h2 = place_at(H2, z=B_top - 0.01)
            why = put(r, held, dest_h2, compliant=True, search_axis=B_axis)
            if why:
                return s.fail(why)
            h_cyl, h_cube = H2, H1

    # 2. Insert the cube into the square hole.
    # We re-see the scene because the box may have shifted during the cylinder's insertion.
    with step(r, 'perceive_box_again') as s:
        sc2 = see(r)
        box2 = max(sc2.all('block'), key=lambda b: b.length if b.length else 0)
        if not box2:
            return s.fail('perception')
        
        # Update the square hole position relative to the shifted box
        B_center2 = box2.center
        B_axis2 = box2.axis
        B_length2 = box2.length if box2.length else 0.14
        
        # We need to determine which end of the shifted box is the square hole.
        # We check if h_cube (from the original box) is closer to H1_new or H2_new.
        H1_new = B_center2 + (B_length2 / 4.0) * B_axis2
        H2_new = B_center2 - (B_length2 / 4.0) * B_axis2
        
        dist1 = np.linalg.norm(np.array(h_cube) - np.array(H1_new))
        dist2 = np.linalg.norm(np.array(h_cube) - np.array(H2_new))
        
        target_cube_xy = H1_new if dist1 < dist2 else H2_new
        
        # Find the cube again
        others2 = [b for b in sc2.all('block') if b != box2]
        cube2 = min(others2, key=lambda b: b.radius if b.radius else 0)
        if not cube2:
            return s.fail('perception')

    with step(r, 'insert_cube') as s:
        # The cube must be aligned with the box's axis.
        dest_cube = place_at(target_cube_xy, z=B_top - 0.01, orient=('axis', B_axis2))
        held, why = pick_for(r, cube2, dest_cube)
        if held is None:
            return s.fail(why)
        
        # Compliant put into the square hole
        why = put(r, held, dest_cube, compliant=True, search_axis=B_axis2)
        if why:
            return s.fail(why)
            
    return None

