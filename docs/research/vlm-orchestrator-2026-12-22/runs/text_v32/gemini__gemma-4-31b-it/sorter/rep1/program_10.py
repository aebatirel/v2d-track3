from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    
    Strategy:
    1. Identify the box as the largest part, the cylinder as the part with the larger radius,
       and the cube as the part with the smaller radius.
    2. Calculate the positions of the two holes (C1, C2) based on the box's center,
       axis, and length.
    3. Attempt to insert the cylinder into C1.
    4. Use see(r) to check if the cylinder entered the box (top height should be below the lid).
    5. If it's still above the lid, the cylinder was placed on the square hole; move it to C2.
    6. Finally, insert the cube into the remaining hole, ensuring its axis is aligned
       with the box's long axis to fit the square hole.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # Box is the largest part by length
        box = max(sc.parts, key=lambda p: p.length)
        others = [p for p in sc.parts if p is not box]
        if len(others) < 2:
            return s.fail('perception')
        
        # Cylinder has a larger radius than the cube
        cyl = max(others, key=lambda p: p.radius)
        cube = min(others, key=lambda p: p.radius)
        
        box_center = box.center
        box_axis = box.axis
        box_length = box.length
        box_top = box.top
        # Azimuth of the box's long axis for cube alignment
        box_az = math.atan2(box_axis[1], box_axis[0])
        
        # Holes are centered in their halves of the lid (L/4 from center)
        C1 = (box_center[0] + (box_length / 4) * box_axis[0], 
              box_center[1] + (box_length / 4) * box_axis[1])
        C2 = (box_center[0] - (box_length / 4) * box_axis[0], 
              box_center[1] - (box_length / 4) * box_axis[1])
        
        s.note(box_center=box_center, box_az=box_az, C1=C1, C2=C2)

    # --- 2. Handle Cylinder ---
    # Use a z-height slightly above the table but below the lid's underside (~4cm).
    # target_z = 0.007 ensures that a ~3cm piece ends up with its top at ~3.7cm.
    target_z = 0.007
    round_hole_coords = None

    with step(r, 'insert_cylinder') as s:
        # Hover high enough to clear the lid (~4.5cm)
        dest_C1 = place_at(C1, z=target_z, hover=box_top + 0.05)
        
        # Pick at 'top' to avoid collision with the box during placement.
        held, why = pick_for(r, cyl, dest_C1, at='top')
        if held is None:
            return s.fail(why)
        
        # Compliant helps the piece slide into the hole.
        put(r, held, dest_C1, compliant=True)
        
        # Verify if it went in by looking at its height relative to the lid.
        sc_after = see(r)
        cyl_found = sc_after.find('block', near=C1, within=0.05)
        
        # If the cylinder's top is still above the lid, C1 must be the square hole.
        if cyl_found and cyl_found.top > box_top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2, z=target_z, hover=box_top + 0.05)
            
            held_cyl, why = pick_for(r, cyl_found, dest_C2, at='top')
            if held_cyl is None:
                return s.fail(why)
            put(r, held_cyl, dest_C2, compliant=True)
            round_hole_coords = C2
        else:
            s.note(status='C1 is round hole')
            round_hole_coords = C1

    # --- 3. Handle Cube ---
    with step(r, 'insert_cube') as s:
        # The cube goes into the hole the cylinder is NOT in.
        square_hole_coords = C2 if round_hole_coords == C1 else C1
        
        # Cube must be aligned with the box axis to fit the square hole.
        dest_cube = place_at(square_hole_coords, z=target_z, 
                             hover=box_top + 0.05, 
                             orient=('axis', box_az))
        
        sc_final = see(r)
        # Identify the cube among the remaining blocks.
        blocks = [p for p in sc_final.parts if p.kind == 'block' and p is not box]
        if not blocks:
            return s.fail('perception')
        
        # The cube is the one with the smaller radius.
        cube_final = min(blocks, key=lambda p: p.radius)
        
        held, why = pick_for(r, cube_final, dest_cube, at='top')
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None
