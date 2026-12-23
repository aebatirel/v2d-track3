from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Goal: Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    
    Strategy:
    1. Identify the box, cylinder, and cube using length and radius.
    2. Calculate the centers of the two holes on the box lid.
    3. Attempt to insert the cylinder into the first hole.
    4. If the cylinder stays on the lid, it must be the square hole; move it to the second hole.
    5. Insert the cube into the remaining (square) hole, ensuring alignment with the box's long axis.
    6. Use a target z just below the lid's underside to ensure reachability and success.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # The box is the largest part by length (~14cm vs ~3cm for pieces)
        box = max(sc.parts, key=lambda p: p.length)
        others = [p for p in sc.parts if p is not box]
        if len(others) < 2:
            return s.fail('perception')
        
        # The cylinder is the larger of the two blocks (radius/width)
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

    # Target z: Lid is 5mm thick. Underside is box_top - 0.005.
    # Setting z to box_top - 0.007 puts the part bottom 2mm below the lid.
    # This is higher than previous attempts, improving reachability.
    target_z = box_top - 0.007
    # Hover height: Just above the lid to ensure clear passage.
    hover_z = box_top + 0.03
    
    round_hole_coords = None

    # --- 2. Handle Cylinder ---
    with step(r, 'insert_cylinder') as s:
        dest_C1 = place_at(C1, z=target_z, hover=hover_z)
        
        # Use 'top' grasp to keep the gripper clear of the lid.
        held, why = pick_for(r, cyl, dest_C1, at='top')
        if held is None:
            return s.fail(why)
        
        # compliant=True helps the piece slide into the hole's bevel.
        put(r, held, dest_C1, compliant=True)
        
        # Check if the cylinder actually went in.
        sc_after = see(r)
        # Search for a block near C1.
        cyl_found = sc_after.find('block', near=C1, within=0.05)
        
        # If the block's top is still above the lid, it didn't fit (square hole).
        if cyl_found and cyl_found.top > box_top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2, z=target_z, hover=hover_z)
            
            # The part is resting on the lid, so its reference point (bottom) is at box_top.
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
        # Recalculate box pose in case it shifted.
        sc_final = see(r)
        box_final = max(sc_final.parts, key=lambda p: p.length)
        box_center_f = box_final.center
        box_axis_f = box_final.axis
        box_length_f = box_final.length
        box_top_f = box_final.top
        box_az_f = math.atan2(box_axis_f[1], box_axis_f[0])
        
        # Calculate current hole coordinates.
        C1_f = (box_center_f[0] + (box_length_f / 4) * box_axis_f[0], 
                box_center_f[1] + (box_length_f / 4) * box_axis_f[1])
        C2_f = (box_center_f[0] - (box_length_f / 4) * box_axis_f[0], 
                box_center_f[1] - (box_length_f / 4) * box_axis_f[1])
        
        # The cube goes into the hole opposite to the cylinder.
        # We compare against the initial C1 to determine which side was the round hole.
        # Initial C1 was (box_center[0] + (box_length/4)*box_axis[0], ...).
        if round_hole_coords[0] > box_center[0] * 0.99: # Rough check for C1
             # Actually, a simpler check: which hole was chosen?
             pass

        # More robust: if round_hole was the "positive axis" side, square is "negative".
        # Use the relative vector from box center to round hole.
        rel_round = (round_hole_coords[0] - box_center[0], round_hole_coords[1] - box_center[1])
        # The square hole is in the opposite direction from the current center.
        sq_dir = (-rel_round[0], -rel_round[1])
        # Normalize it and multiply by L/4 to get the offset.
        dist = math.sqrt(sq_dir[0]**2 + sq_dir[1]**2)
        sq_offset = (sq_dir[0]/dist * (box_length_f/4), sq_dir[1]/dist * (box_length_f/4))
        square_hole_coords = (box_center_f[0] + sq_offset[0], box_center_f[1] + sq_offset[1])
        
        # The cube MUST be aligned with the box axis to fit the square hole.
        dest_cube = place_at(square_hole_coords, z=box_top_f - 0.007, 
                             hover=box_top_f + 0.03, 
                             orient=('axis', box_az_f))
        
        # Identify the cube among remaining blocks.
        blocks = [p for p in sc_final.parts if p.kind == 'block' and p is not box_final]
        if not blocks:
            return s.fail('perception')
        
        cube_final = min(blocks, key=lambda p: p.radius)
        
        held, why = pick_for(r, cube_final, dest_cube, at='top')
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None
