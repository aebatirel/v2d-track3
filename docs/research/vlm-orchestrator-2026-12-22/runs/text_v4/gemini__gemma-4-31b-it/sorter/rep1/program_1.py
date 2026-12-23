from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Put a cube and a cylinder into a shape-sorter box.
    
    The box has a square hole and a round hole. 
    - The cylinder fits only the round hole.
    - The cube fits only the square hole and needs to be aligned with the box's axes.
    - The cylinder is larger than the square hole, so it can be used to identify the holes.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # Find the box: it's the largest block or tray with length ~14cm.
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            # Sort blocks by length descending to find the box.
            sorted_blocks = sorted(all_blocks, key=lambda b: b.length if b.length else 0, reverse=True)
            for b in sorted_blocks:
                if b.length > 0.10:
                    box = b
                    break
        
        if box is None:
            return s.fail('perception')
        
        # Find the cylinder: seen as a disc.
        cyl = sc.find('disc')
        if cyl is None:
            return s.fail('perception')
        
        # Find the cube: seen as a block, distinct from the box.
        cube = None
        all_blocks = sc.all('block')
        for b in all_blocks:
            if b != box and b.length < 0.05: # Cube edge is 3.0-3.4cm
                cube = b
                break
        
        if cube is None:
            return s.fail('perception')

    # Box geometry and hole calculations.
    # The holes are centered in each half of the lid along the long axis.
    B_center = box.center
    B_axis = box.axis
    B_top = box.top
    B_length = box.length if box.length else 0.14
    
    H1 = B_center + (B_length / 4.0) * B_axis
    H2 = B_center - (B_length / 4.0) * B_axis
    
    # 1. Identify which hole is round using the cylinder.
    # The cylinder's diameter is larger than the square hole's side.
    with step(r, 'identify_holes') as s:
        # Try inserting the cylinder into H1.
        dest1 = place_at(H1, z=B_top - 0.01)
        held, why = pick_for(r, cyl, dest1)
        if held is None:
            return s.fail(why)
        
        # Hover just above H1.
        hover_pos = place_at(H1, z=B_top + 0.02)
        r.move_line(held.tcp_for(hover_pos), topdown_R(held.plan.az), T=1.0)
        
        # Attempt compliant insertion to check if H1 is the round hole.
        # r.insert returns seated=True if the part reached the target depth.
        seated, offset, worst, searches = r.insert(
            H1, 
            B_top + 0.02, 
            B_top - 0.02, 
            T=2.0, 
            R=topdown_R(held.plan.az), 
            search_axis=B_axis
        )
        
        if seated:
            # H1 is the round hole.
            let_go(r, held)
            H_cyl, H_cube = H1, H2
            s.note(hole_type='H1_round')
        else:
            # H1 is the square hole, so H2 must be the round one.
            r.lift(0.05, topdown_R(held.plan.az), T=1.0)
            let_go(r, held)
            H_cyl, H_cube = H2, H1
            s.note(hole_type='H2_round')

    # 2. Insert the cylinder if it wasn't already inserted in the first step.
    if H_cyl == H2:
        with step(r, 'insert_cylinder') as s:
            dest_cyl = place_at(H_cyl, z=B_top - 0.01)
            held, why = pick_for(r, cyl, dest_cyl)
            if held is None:
                return s.fail(why)
            
            # Use put with compliance and search axis to ensure it settles in.
            why = put(r, held, dest_cyl, compliant=True, search_axis=B_axis)
            if why:
                return s.fail(why)

    # 3. Insert the cube into the square hole.
    # The cube must be aligned with the box's sides (parallel to the long axis).
    with step(r, 'insert_cube') as s:
        # orient=('axis', B_axis) aligns the cube's long axis with the box's.
        dest_cube = place_at(H_cube, z=B_top - 0.01, orient=('axis', B_axis))
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        # Use compliant put to handle the tight fit.
        why = put(r, held, dest_cube, compliant=True, search_axis=B_axis)
        if why:
            return s.fail(why)
            
    return None

