from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Put a cube and a cylinder into a shape-sorter box.
    The box has a round hole (for the cylinder) and a square hole (for the cube).
    The cylinder is slightly wider than the square hole.
    The cube fits the square hole only when aligned with the box's axes.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # The box is the largest block.
        box = max(blocks, key=lambda b: b.length if b.length else 0)
        others = [b for b in blocks if b is not box]
        
        # The cylinder is wider than the cube.
        # Diameter: 3.6-4.0 cm, Cube edge: 3.0-3.4 cm.
        cyl = max(others, key=lambda b: b.radius if b.radius else 0)
        cube = min(others, key=lambda b: b.radius if b.radius else 0)
        
        if not box or not cyl or not cube:
            return s.fail('perception')
        
        s.note(box_center=box.center, cyl_center=cyl.center, cube_center=cube.center)

    # Box geometry
    b_center = np.array(box.center)
    b_axis = np.array(box.axis)
    b_top = box.top
    b_len = box.length if box.length else 0.14
    b_az = np.arctan2(b_axis[1], b_axis[0])
    
    # Hole centers are roughly at +/- length/4 from center along the long axis.
    h1_xy = b_center + (b_len / 4.0) * b_axis
    h2_xy = b_center - (b_len / 4.0) * b_axis
    
    # 2. Insert Cylinder (Probe to identify which hole is round)
    with step(r, 'probe_and_insert_cyl') as s:
        # Plan to pick the cylinder and approach the first hole (H1)
        place_h1 = place_at(h1_xy, z=b_top - 0.01)
        held_cyl, why = pick_for(r, cyl, place_h1)
        if held_cyl is None:
            return s.fail(why)
        
        # Use r.insert to probe H1. 
        # First, move to the starting position above the hole.
        z_from = b_top + 0.02
        z_to = b_top - 0.01
        R_grasp = topdown_R(held_cyl.plan.az)
        
        r.move_line([h1_xy[0], h1_xy[1], z_from], R_grasp, T=1.0)
        
        h_fn = lambda u: z_from + u * (z_to - z_from)
        seated, offset, worst, searches = r.insert(
            h1_xy, 
            z_from, 
            z_to, 
            T=2.0, 
            R=R_grasp, 
            h_fn=h_fn, 
            search_axis=b_axis
        )
        
        if seated:
            # H1 is the round hole.
            s.note(hole_type='h1_round')
            let_go(r, held_cyl)
            target_cube_xy = h2_xy
        else:
            # H1 is the square hole, so H2 must be the round hole.
            s.note(hole_type='h2_round')
            # Lift back up to clear the lid before moving to H2
            r.lift(0.05, R_grasp, T=0.5)
            
            # Place cylinder into H2
            place_h2 = place_at(h2_xy, z=b_top - 0.01)
            why_put = put(r, held_cyl, place_h2, compliant=True, search_axis=b_axis)
            if why_put:
                return s.fail(why_put)
            target_cube_xy = h1_xy

    # 3. Insert Cube
    # The box might have shifted during the first insertion. Re-detect box.
    with step(r, 'final_perception') as s:
        sc2 = see(r)
        blocks2 = sc2.all('block')
        if not blocks2:
            return s.fail('perception')
        
        box2 = max(blocks2, key=lambda b: b.length if b.length else 0)
        if not box2:
            return s.fail('perception')
        
        b_center2 = np.array(box2.center)
        b_axis2 = np.array(box2.axis)
        b_len2 = box2.length if box2.length else 0.14
        b_top2 = box2.top
        b_az2 = np.arctan2(b_axis2[1], b_axis2[0])
        
        # Identify the square hole position based on the cylinder's location
        h1_new = b_center2 + (b_len2 / 4.0) * b_axis2
        h2_new = b_center2 - (b_len2 / 4.0) * b_axis2
        
        # target_cube_xy was identified in the probe phase
        dist1 = np.linalg.norm(np.array(target_cube_xy) - h1_new)
        dist2 = np.linalg.norm(np.array(target_cube_xy) - h2_new)
        cube_hole_final = h1_new if dist1 < dist2 else h2_new
        
        # Re-find the cube (the smallest block remaining)
        others2 = [b for b in blocks2 if b is not box2]
        if not others2:
            return s.fail('perception')
        cube2 = min(others2, key=lambda b: b.radius if b.radius else 0)
        if not cube2:
            return s.fail('perception')

    with step(r, 'insert_cube') as s:
        # The cube MUST be aligned with the box's axes to fit the square hole.
        # orient=('axis', b_az2) ensures the cube's faces are parallel to the box.
        place_cube = place_at(cube_hole_final, z=b_top2 - 0.01, orient=('axis', b_az2))
        held_cube, why = pick_for(r, cube2, place_cube)
        if held_cube is None:
            return s.fail(why)
        
        # Use compliant put to allow the bevel to guide the cube into the hole.
        why_put = put(r, held_cube, place_cube, compliant=True, search_axis=b_axis2)
        if why_put:
            return s.fail(why_put)
            
    return None

