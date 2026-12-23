from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole for the cylinder and a square hole for the cube.
    The holes are centered in each half of the box's lid along its long axis.
    """
    
    # Helper to check if any part (besides the box) is still on top of a hole
    def is_part_at(sc, xy, box, within=0.03):
        for p in sc.all():
            if p == box:
                continue
            if np.linalg.norm(np.array(p.center) - np.array(xy)) < within:
                return True
        return False

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Identify box: it is the largest part by footprint
        sorted_parts = sorted(all_parts, key=lambda p: p.length * p.width, reverse=True)
        box = sorted_parts[0]
        others = sorted_parts[1:]
        
        # Distinguish cylinder and cube among the remaining two parts
        # The cylinder is wider (radius is larger) than the cube's side half
        if len(others) < 2:
            return s.fail('perception')
        
        p_a, p_b = others[0], others[1]
        if p_a.radius > p_b.radius:
            cylinder, cube = p_a, p_b
        else:
            cylinder, cube = p_b, p_a
        
        s.note(box=box.kind, cylinder=cylinder.kind, cube=cube.kind)

    # The holes are centered in each half of the box's lid
    # box.axis is the unit vector along the long axis
    p1 = np.array(box.center) + (box.length / 4.0) * np.array(box.axis)
    p2 = np.array(box.center) - (box.length / 4.0) * np.array(box.axis)
    
    # Step 1: Try to put the cylinder in the first hole (p1)
    with step(r, 'cylinder_p1') as s:
        # The cylinder doesn't need a specific orientation
        dest1 = place_at(p1, z=box.top, compliant=True)
        held, why = pick_for(r, cylinder, dest1)
        if held is None:
            return s.fail(why)
        
        put_res = put(r, held, dest1, compliant=True)
        if put_res:
            return s.fail(put_res)

    # Check if the cylinder actually went through the hole
    # If it is still on the lid, it must be the wrong hole (the square one)
    with step(r, 'check_cylinder') as s:
        sc = see(r)
        if is_part_at(sc, p1, box):
            s.note(result='wrong_hole')
            # Cylinder is on top of the square hole at p1; it must go to p2
            cylinder_hole = p2
            cube_hole = p1
            
            # Pick it back up from p1 and put it in p2
            with step(r, 'cylinder_p2') as s2:
                dest2 = place_at(p2, z=box.top, compliant=True)
                held, why = pick_for(r, cylinder, dest2)
                if held is None:
                    return s2.fail(why)
                put_res = put(r, held, dest2, compliant=True)
                if put_res:
                    return s2.fail(put_res)
        else:
            s.note(result='correct_hole')
            # Cylinder went into the round hole at p1
            cylinder_hole = p1
            cube_hole = p2

    # Step 2: Put the cube in the remaining hole
    # The cube must be aligned with the box's axis to fit through the square hole
    with step(r, 'cube_insertion') as s:
        dest_cube = place_at(cube_hole, z=box.top, orient=('axis', box.axis), compliant=True)
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        put_res = put(r, held, dest_cube, compliant=True)
        if put_res:
            return s.fail(put_res)

    return None

