from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Goal: Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    
    Strategy:
    1. Identify the box, cylinder, and cube using size (length and radius).
    2. Calculate the coordinates of the two holes (C1, C2) based on the box's geometry.
    3. Attempt to insert the cylinder into the first hole (C1).
    4. If the cylinder does not fit (remains on the lid), move it to the second hole (C2).
    5. Identify the square hole (the one the cylinder didn't use).
    6. Insert the cube into the square hole, ensuring alignment with the box's long axis.
    7. Use a target z and hover height that ensure the gripper clears the lid while 
       the piece is inserted enough to be considered "inside".
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # The box is the largest part by length (~14cm)
        box = max(sc.parts, key=lambda p: p.length)
        if box.length < 0.1:
            return s.fail('perception')
            
        others = [p for p in sc.parts if p is not box]
        if len(others) < 2:
            return s.fail('perception')
        
        # The cylinder is the wider of the two pieces
        cyl = max(others, key=lambda p: p.radius)
        cube = min(others, key=lambda p: p.radius)
        
        box_center = box.center
        box_axis = box.axis
        box_length = box.length
        box_top = box.top
        
        # Holes are centered in each half of the lid (L/4 from center)
        C1 = (box_center[0] + (box_length / 4) * box_axis[0], 
              box_center[1] + (box_length / 4) * box_axis[1])
        C2 = (box_center[0] - (box_length / 4) * box_axis[0], 
              box_center[1] - (box_length / 4) * box_axis[1])
        
        s.note(box_center=box_center, C1=C1, C2=C2)

    # Target z: Lid is 5mm thick. Bottom of part at box_top - 8mm puts it 3mm below underside.
    # This height is usually reachable and ensures the part is counted as "in".
    target_z = box_top - 0.008
    # Hover height: Sufficiently high to avoid any collisions during carry.
    hover_z = box_top + 0.05
    
    round_hole_coords = None

    # --- 2. Handle Cylinder ---
    with step(r, 'insert_cylinder') as s:
        # Try inserting cylinder into C1
        dest_C1 = place_at(C1, z=target_z, hover=hover_z)
        
        # 'top' grasp ensures the gripper stays far above the lid
        held, why = pick_for(r, cyl, dest_C1, at='top')
        if held is None:
            return s.fail(why)
        
        # compliant=True allows the piece to center itself using the hole's bevel
        put(r, held, dest_C1, compliant=True)
        
        # Verify insertion via perception
        sc_after = see(r)
        cyl_found = sc_after.find('block', near=C1, within=0.05)
        
        # If a block is still seen at C1 and its top is above the lid, it's the square hole.
        if cyl_found and cyl_found.top > box_top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2, z=target_z, hover=hover_z)
            
            # The part is resting on the lid (z=box_top)
            held_cyl, why = pick_for(r, cyl_found, dest_C2, at='top', ref_z=box_top)
            if held_cyl is None:
                return s.fail(why)
            put(r, held_cyl, dest_C2, compliant=True)
            round_hole_coords = C2
        else:
            s.note(status='C1 is round hole')
            round_hole_coords = C1

    # --- 3. Handle Cube ---
    with step(r, 'insert_cube') as s:
        # Recalculate box pose as it may have shifted during cylinder insertion
        sc_final = see(r)
        box_final = max(sc_final.parts, key=lambda p: p.length)
        if box_final is None:
            return s.fail('perception')
            
        box_center_f = box_final.center
        box_axis_f = box_final.axis
        box_length_f = box_final.length
        box_top_f = box_final.top
        box_az_f = math.atan2(box_axis_f[1], box_axis_f[0])
        
        # Determine the square hole location (opposite the round hole)
        # Use relative vector from initial center to round hole to find the direction
        rel_round = (round_hole_coords[0] - box_center[0], round_hole_coords[1] - box_center[1])
        dist_round = math.sqrt(rel_round[0]**2 + rel_round[1]**2)
        # Square hole is in the opposite direction from the current box center
        sq_dir = (-rel_round[0]/dist_round, -rel_round[1]/dist_round)
        square_hole_coords = (box_center_f[0] + sq_dir[0] * (box_length_f/4), 
                              box_center_f[1] + sq_dir[1] * (box_length_f/4))
        
        # Cube MUST be aligned with the box long axis to fit through the square hole.
        dest_cube = place_at(square_hole_coords, z=box_top_f - 0.008, 
                             hover=box_top_f + 0.05, 
                             orient=('axis', box_az_f))
        
        # Identify the cube from remaining blocks
        blocks = [p for p in sc_final.parts if p.kind == 'block' and p is not box_final]
        if not blocks:
            return s.fail('perception')
        
        cube_final = min(blocks, key=lambda p: p.radius)
        
        # Use 'top' grasp to avoid colliding with the lid during insertion
        held, why = pick_for(r, cube_final, dest_cube, at='top')
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None
