from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Goal: Put a cube and a cylinder into a toy shape-sorter box.
    
    Strategy:
    1. Identify parts: Box (largest), Cylinder (larger radius block), Cube (smaller radius block).
    2. Calculate hole centers (C1, C2) based on box center and axis.
    3. Attempt to place the cylinder in C1.
    4. If the cylinder is still above the lid (detected via see(r)), it means C1 is the square hole.
       Pick it up and place it in C2.
    5. Identify the remaining hole as the square hole and insert the cube, 
       ensuring alignment with the box's axis.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # Box is the largest part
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
        box_az = math.atan2(box_axis[1], box_axis[0])
        
        # Holes are centred in their half of the lid (L/4 from center)
        C1 = (box_center[0] + (box_length / 4) * box_axis[0], 
              box_center[1] + (box_length / 4) * box_axis[1])
        C2 = (box_center[0] - (box_length / 4) * box_axis[0], 
              box_center[1] - (box_length / 4) * box_axis[1])
        
        s.note(box_center=box_center, box_az=box_az, C1=C1, C2=C2)

    # Target z: reference point (underside) height.
    # Box floor is 4mm. We set z=0.01 (1cm) so it's well inside but not pushing too hard.
    target_z = 0.01
    # Hover height: clear the lid (~4.5cm) by a safe margin.
    hover_z = box_top + 0.04
    
    round_hole_coords = None

    # --- 2. Handle Cylinder ---
    with step(r, 'insert_cylinder') as s:
        dest_C1 = place_at(C1, z=target_z, hover=hover_z)
        
        # Use 'mid' height grasp. 'top' might cause reachability issues for some poses.
        held, why = pick_for(r, cyl, dest_C1, at='mid')
        if held is None:
            return s.fail(why)
        
        # compliant=True allows the cylinder to slide into the round hole.
        put(r, held, dest_C1, compliant=True)
        
        # Verify if it went in.
        sc_after = see(r)
        # The cylinder might have shifted slightly.
        cyl_found = sc_after.find('block', near=C1, within=0.05)
        
        # If the cylinder is still above the lid, C1 was the square hole.
        # A piece inside the box should have its top < box_top + tolerance.
        if cyl_found and cyl_found.top > box_top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2, z=target_z, hover=hover_z)
            
            # Use ref_z=box_top since the cylinder is resting on the lid.
            held_cyl, why = pick_for(r, cyl_found, dest_C2, at='mid', ref_z=box_top)
            if held_cyl is None:
                return s.fail(why)
            put(r, held_cyl, dest_C2, compliant=True)
            round_hole_coords = C2
        else:
            s.note(status='C1 is round hole')
            round_hole_coords = C1

    # --- 3. Handle Cube ---
    with step(r, 'insert_cube') as s:
        # Recalculate box position in case it shifted during cylinder insertion.
        sc_final = see(r)
        box_final = max(sc_final.parts, key=lambda p: p.length)
        box_center_f = box_final.center
        box_axis_f = box_axis # Assume orientation didn't change much
        box_az_f = math.atan2(box_axis_f[1], box_axis_f[0])
        
        # The cube goes into the hole the cylinder is NOT in.
        if round_hole_coords == C1:
            square_hole_coords = (box_center_f[0] - (box_length / 4) * box_axis_f[0], 
                                  box_center_f[1] - (box_length / 4) * box_axis_f[1])
        else:
            square_hole_coords = (box_center_f[0] + (box_length / 4) * box_axis_f[0], 
                                  box_center_f[1] + (box_length / 4) * box_axis_f[1])
        
        # Cube must be aligned with the box axis to fit the square hole.
        dest_cube = place_at(square_hole_coords, z=target_z, 
                             hover=hover_z, 
                             orient=('axis', box_az_f))
        
        # Identify the cube among remaining blocks.
        blocks = [p for p in sc_final.parts if p.kind == 'block' and p is not box_final]
        if not blocks:
            return s.fail('perception')
        
        cube_final = min(blocks, key=lambda p: p.radius)
        
        held, why = pick_for(r, cube_final, dest_cube, at='mid')
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None

