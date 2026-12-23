from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    
    Strategy:
    1. Identify the box and the two pieces using the initial scene.
    2. Store the box's geometry (center, axis, length) immediately to avoid 
       misclassification (the box might be seen as a 'lid' once a piece is on it).
    3. Try to insert the cylinder into one of the holes (C1).
    4. If the cylinder doesn't seat (detected by its height in a subsequent look), 
       it's the square hole; move the cylinder to the other hole (C2).
    5. Insert the cube into the remaining hole, ensuring its axis is aligned 
       with the box's axis.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # The box is the largest, followed by the cylinder and then the cube.
        # Parts in sc.parts are sorted by size (largest first).
        sorted_parts = sc.parts
        box = sorted_parts[0]
        cyl = sorted_parts[1]
        cube = sorted_parts[2]
        
        # Store fixed box geometry to avoid issues with later misclassification
        box_center = box.center
        box_axis = box.axis
        box_length = box.length
        box_top = box.top
        box_az = math.atan2(box_axis[1], box_axis[0])
        
        # Holes are centered in each half of the lid, roughly L/4 from the center.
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
        # Find the cylinder near C1.
        cyl_found = sc_after.find('block', near=C1, within=0.05)
        
        # If the cylinder is still above the lid, C1 must be the square hole.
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
        # Determine square hole coordinates based on where the cylinder went.
        dist_C1 = math.dist(round_hole_coords, C1)
        dist_C2 = math.dist(round_hole_coords, C2)
        square_hole_coords = C2 if dist_C1 < dist_C2 else C1
        
        # Cube needs orientation aligned with box axis to fit the square hole.
        dest_cube = place_at(square_hole_coords, z=0.005, 
                             hover=box_top + 0.05, 
                             orient=('axis', box_az))
        
        # Identify the cube in the current scene (the remaining block).
        sc_final = see(r)
        # The cube is the smaller block (excluding the box, which might be misclassified).
        # Filter parts to find the one nearest to the cube's starting position or the smallest.
        blocks = [p for p in sc_final.parts if p.length < 0.10]
        if not blocks:
            return s.fail('perception')
        
        cube_final = min(blocks, key=lambda p: p.radius if p.radius else 1.0)
        
        held, why = pick_for(r, cube_final, dest_cube)
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None

ACTION: TEST
