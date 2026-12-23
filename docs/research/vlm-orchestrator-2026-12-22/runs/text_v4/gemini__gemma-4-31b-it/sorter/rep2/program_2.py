from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole for the cylinder and a square hole for the cube.
    The holes are centered in each half of the box's lid along its long axis.
    """
    
    # Helper to identify the box and pieces
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Box is the largest part by footprint (roughly 14x7.5 cm)
        sorted_parts = sorted(all_parts, key=lambda p: p.length * p.width, reverse=True)
        box = sorted_parts[0]
        others = sorted_parts[1:]
        
        if len(others) < 2:
            return s.fail('perception')
        
        # Cylinder is wider (radius 1.8-2.0cm) than the cube's half-edge (1.5-1.7cm)
        p_a, p_b = others[0], others[1]
        if p_a.radius > p_b.radius:
            cylinder, cube = p_a, p_b
        else:
            cylinder, cube = p_b, p_a
        
        s.note(box_kind=box.kind, cyl_kind=cylinder.kind, cube_kind=cube.kind)

    # Holes are centered in each half of the box's lid
    # box.axis is the unit vector along the long axis
    box_axis = np.array(box.axis)
    box_center = np.array(box.center)
    p1 = box_center + (box.length / 4.0) * box_axis
    p2 = box_center - (box.length / 4.0) * box_axis
    
    # Box internal floor is 4mm above the table
    box_floor = 0.004

    # Step 1: Try to put the cylinder in the first hole (p1)
    with step(r, 'cylinder_p1') as s:
        # Use z=box_floor to push the part all the way down if it fits
        dest1 = place_at(p1, z=box_floor)
        held, why = pick_for(r, cylinder, dest1)
        if held is None:
            return s.fail(why)
        
        # compliant=True is essential for insertions to avoid knocking the box
        put_res = put(r, held, dest1, compliant=True)
        if put_res:
            return s.fail(put_res)

    # Check if the cylinder actually went through the hole
    with step(r, 'check_cylinder') as s:
        sc = see(r)
        # Find if any part (excluding the box) is still at p1
        rem = sc.find(None, near=p1, within=0.03, exclude=[box])
        if rem is not None:
            s.note(result='wrong_hole')
            # Cylinder is stuck on the lid; it must be the square hole.
            # It belongs in p2, and the cube belongs in p1.
            cylinder_hole = p2
            cube_hole = p1
            
            with step(r, 'cylinder_to_p2') as s2:
                dest2 = place_at(p2, z=box_floor)
                held, why = pick_for(r, cylinder, dest2)
                if held is None:
                    return s2.fail(why)
                put_res = put(r, held, dest2, compliant=True)
                if put_res:
                    return s2.fail(put_res)
        else:
            s.note(result='correct_hole')
            cylinder_hole = p1
            cube_hole = p2

    # Step 2: Put the cube in the remaining hole
    # The cube must be aligned with the box's long axis to fit the square hole
    with step(r, 'cube_insertion') as s:
        # orient=('axis', box_axis) aligns the cube's axis with the box's long axis
        dest_cube = place_at(cube_hole, z=box_floor, orient=('axis', box_axis))
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        put_res = put(r, held, dest_cube, compliant=True)
        if put_res:
            return s.fail(put_res)

    return None
