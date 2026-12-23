from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    
    Strategy:
    1. Identify the box (largest part), the cylinder (larger of the remaining two), 
       and the cube (smallest).
    2. Calculate the positions of the two holes (C1, C2) based on the box's center, 
       axis, and length.
    3. Try to insert the cylinder into C1.
    4. Use see(r) to check if the cylinder actually entered the box by checking its top height.
    5. If it's still above the lid, the cylinder is in the square hole; move it to C2.
    6. Finally, insert the cube into the remaining hole, ensuring it's aligned 
       with the box's long axis.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # Box is the largest part.
        # Pieces are identified by size: cylinder is larger than the cube.
        sorted_parts = sorted(sc.parts, key=lambda p: p.length, reverse=True)
        box = sorted_parts[0]
        others = sorted_parts[1:]
        # Sort the others by radius to distinguish cylinder from cube
        others = sorted(others, key=lambda p: p.radius, reverse=True)
        cyl = others[0]
        cube = others[1]
        
        # Store box geometry
        box_center = box.center
        box_axis = box.axis
        box_length = box.length
        box_top = box.top
        # Azimuth of the box's long axis for cube alignment
        box_az = math.atan2(box_axis[1], box_axis[0])
        
        # Holes are roughly L/4 from the center along the axis
        C1 = (box_center[0] + (box_length / 4) * box_axis[0], 
              box_center[1] + (box_length / 4) * box_axis[1])
        C2 = (box_center[0] - (box_length / 4) * box_axis[0], 
              box_center[1] - (box_length / 4) * box_axis[1])
        
        s.note(box_center=box_center, box_az=box_az, C1=C1, C2=C2)

    # --- 2. Handle Cylinder ---
    # The cylinder fits only in the round hole. We try C1 first.
    round_hole_coords = None
    with step(r, 'insert_cylinder') as s:
        # Reference point (bottom) goes to 0.005m (near the floor).
        # Hover high enough to clear the lid.
        dest_C1 = place_at(C1, z=0.005, hover=box_top + 0.05)
        
        held, why = pick_for(r, cyl, dest_C1)
        if held is None:
            return s.fail(why)
        
        # Compliant=True helps the cylinder slide into the hole without tipping the box.
        put(r, held, dest_C1, compliant=True)
        
        # Verify if it went in by looking at its height.
        sc_after = see(r)
        # The cylinder is the larger block near C1.
        cyl_found = sc_after.find('block', near=C1, within=0.05)
        
        # If the cylinder is still above the lid, C1 must be the square hole.
        # Lid is ~4.5cm; if top > 4.5cm, it's on top.
        if cyl_found and cyl_found.top > box_top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2, z=0.005, hover=box_top + 0.05)
            
            held_cyl, why = pick_for(r, cyl_found, dest_C2)
            if held_cyl is None:
                return s.fail(why)
            put(r, held_cyl, dest_C2, compliant=True)
            round_hole_coords = C2
        else:
            s.note(status='C1 is round hole')
            round_hole_coords = C1

    # --- 3. Handle Cube ---
    # The cube goes into the square hole (the one the cylinder is NOT in).
    with step(r, 'insert_cube') as s:
        # Determine square hole coordinates
        dist_C1 = math.dist(round_hole_coords, C1)
        dist_C2 = math.dist(round_hole_coords, C2)
        square_hole_coords = C2 if dist_C1 < dist_C2 else C1
        
        # Cube needs orientation aligned with box axis to fit the square hole.
        dest_cube = place_at(square_hole_coords, z=0.005, 
                             hover=box_top + 0.05, 
                             orient=('axis', box_az))
        
        # Identify the cube in the current scene.
        sc_final = see(r)
        # Filter parts to find the smaller block (the cube).
        blocks = [p for p in sc_final.parts if p.kind == 'block' and p.length < 0.10]
        if not blocks:
            return s.fail('perception')
        
        # Smallest remaining block is the cube.
        cube_final = min(blocks, key=lambda p: p.radius if p.radius else 1.0)
        
        held, why = pick_for(r, cube_final, dest_cube)
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None

