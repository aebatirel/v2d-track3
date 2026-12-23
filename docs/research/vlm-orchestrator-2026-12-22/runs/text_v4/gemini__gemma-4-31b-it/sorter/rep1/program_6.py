from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Put a cube and a cylinder into a shape-sorter box.
    - Box has a round hole (cylinder) and a square hole (cube).
    - Cylinder is slightly wider than the square hole.
    - Cube fits square hole only when aligned.
    - Box can move; must avoid tipping it.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Box is the largest block
        box = max(blocks, key=lambda b: b.length if b.length else 0)
        others = [b for b in blocks if b is not box]
        
        # Cylinder is wider than the cube
        # Cyl diameter: 3.6-4.0 cm, Cube edge: 3.0-3.4 cm.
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
    
    # Hole centers are roughly at +/- length/4 from center along long axis
    h1_xy = b_center + (b_len / 4.0) * b_axis
    h2_xy = b_center - (b_len / 4.0) * b_axis
    
    # 2. Insert Cylinder and Identify Holes
    with step(r, 'insert_cyl') as s:
        # Plan a pick for the cylinder targeting H1
        place_h1 = place_at(h1_xy, z=0.01, hover=b_top + 0.02)
        held_cyl, why = pick_for(r, cyl, place_h1)
        if held_cyl is None:
            return s.fail(why)
        
        # Use r.insert to probe H1
        z_from = b_top + 0.02
        z_to = 0.01
        R_grasp = topdown_R(held_cyl.plan.az)
        
        # Carry to H1
        r.move_line([h1_xy[0], h1_xy[1], z_from], R_grasp, T=1.0)
        
        # Try to push the cylinder into H1
        # h_fn is a simple linear descent
        h_fn = lambda u: z_from + u * (z_to - z_from)
        r.insert(h1_xy, z_from, z_to, T=2.0, R=R_grasp, h_fn=h_fn, search_axis=b_axis)
        
        # Check TCP height to see if it went through the lid
        # If the cylinder stopped at the lid, TCP Z will be around z_from + part_height
        # If it went through, it will be significantly lower.
        current_z = r.tcp()[2]
        
        # Threshold: if TCP Z is more than 1cm below the starting Z, it likely entered
        if current_z < z_from - 0.01:
            s.note(hole_type='h1_round')
            # Already in H1, just release
            let_go(r, held_cyl)
            cube_hole_xy = h2_xy
        else:
            s.note(hole_type='h2_round')
            # H1 is the square hole. Move to H2.
            # First, lift up to clear the lid
            r.lift(0.05, R_grasp, T=0.5)
            
            # Put cylinder into H2
            place_h2 = place_at(h2_xy, z=0.01, hover=b_top + 0.02)
            why_put = put(r, held_cyl, place_h2, compliant=True, search_axis=b_axis)
            if why_put:
                return s.fail(why_put)
            cube_hole_xy = h1_xy

    # 3. Insert Cube
    # Box might have shifted. Re-detect it.
    with step(r, 'perception_cube') as s:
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
        
        # Map previous hole selection to new box coordinates
        h1_new = b_center2 + (b_len2 / 4.0) * b_axis2
        h2_new = b_center2 - (b_len2 / 4.0) * b_axis2
        
        dist1 = np.linalg.norm(np.array(cube_hole_xy) - h1_new)
        dist2 = np.linalg.norm(np.array(cube_hole_xy) - h2_new)
        final_cube_hole = h1_new if dist1 < dist2 else h2_new
        
        # Find the cube
        others2 = [b for b in blocks2 if b is not box2]
        if not others2:
            return s.fail('perception')
        cube2 = min(others2, key=lambda b: b.radius if b.radius else 0)
        if not cube2:
            return s.fail('perception')

    with step(r, 'insert_cube') as s:
        # The cube MUST be aligned with the box's long axis to fit the square hole
        # orient=('axis', b_az2) aligns the cube's long axis with the box's azimuth
        place_cube = place_at(final_cube_hole, z=0.01, hover=b_top2 + 0.02, orient=('axis', b_az2))
        held_cube, why = pick_for(r, cube2, place_cube)
        if held_cube is None:
            return s.fail(why)
        
        # Use compliant put for the tight square hole fit
        # Search axis along the box's long axis to help find the hole center
        why_put = put(r, held_cube, place_cube, compliant=True, search_axis=b_axis2)
        if why_put:
            return s.fail(why_put)
            
    return None

ACTION: TEST
