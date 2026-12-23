from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole for the cylinder and a square hole for the cube.
    The holes are centered in each half of the box's lid along its long axis.
    """
    
    # Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Box is the largest part by footprint
        sorted_parts = sorted(all_parts, key=lambda p: p.length * p.width, reverse=True)
        box = sorted_parts[0]
        others = sorted_parts[1:]
        
        if len(others) < 2:
            return s.fail('perception')
        
        # Cylinder is wider than the cube (radius is half-width for blocks)
        p_a, p_b = others[0], others[1]
        if p_a.radius > p_b.radius:
            cylinder, cube = p_a, p_b
        else:
            cylinder, cube = p_b, p_a
        
        s.note(box_kind=box.kind, cyl_kind=cylinder.kind, cube_kind=cube.kind)

    # Calculate hole positions
    # box.axis is the unit vector along the long axis
    box_axis = np.array(box.axis)
    box_center = np.array(box.center)
    p1 = box_center + (box.length / 4.0) * box_axis
    p2 = box_center - (box.length / 4.0) * box_axis
    
    # Box internal floor height from task description
    box_floor = 0.004
    # Convert box axis to angle for orient=('axis', az)
    box_az = np.arctan2(box_axis[1], box_axis[0])

    # Step 1: Try to put the cylinder in the first hole (p1)
    # Using compliant=True in put() to avoid tipping the box if the hole is wrong.
    with step(r, 'cylinder_attempt_p1') as s:
        dest1 = place_at(p1, z=box_floor)
        held, why = pick_for(r, cylinder, dest1)
        if held is None:
            return s.fail(why)
        
        # compliant=True is key for insertions
        put_res = put(r, held, dest1, compliant=True)
        if put_res:
            return s.fail(put_res)

    # Verify if the cylinder went through the hole
    with step(r, 'verify_cylinder') as s:
        sc = see(r)
        # If any part (besides the box) is still near p1, it didn't go in.
        # We exclude the box and check for a part in the vicinity of p1.
        rem = sc.find(None, near=p1, within=0.04, exclude=[box])
        if rem is not None:
            s.note(result='stuck_on_lid', part_kind=rem.kind)
            # Cylinder did not fit p1 -> p1 is the square hole, p2 is the round hole.
            cylinder_hole = p2
            cube_hole = p1
            
            # We must now move the cylinder from p1 to p2.
            # It is currently resting on the lid at p1.
            with step(r, 'cylinder_to_p2') as s2:
                dest2 = place_at(p2, z=box_floor)
                # Pick it up from where it is now (rem is the part at p1)
                held, why = pick_for(r, rem, dest2)
                if held is None:
                    return s2.fail(why)
                put_res = put(r, held, dest2, compliant=True)
                if put_res:
                    return s2.fail(put_res)
        else:
            s.note(result='inserted_p1')
            # Cylinder fit p1 -> p1 is the round hole, p2 is the square hole.
            cylinder_hole = p1
            cube_hole = p2

    # Step 2: Put the cube in the designated square hole
    # The cube MUST be aligned with the box axes to fit the square hole.
    with step(r, 'cube_insertion') as s:
        # orient=('axis', box_az) aligns the cube's long axis with the box's long axis.
        dest_cube = place_at(cube_hole, z=box_floor, orient=('axis', box_az))
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        put_res = put(r, held, dest_cube, compliant=True)
        if put_res:
            return s.fail(put_res)

    return None
