from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Goal: Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    
    Strategy:
    1. Identify the box, cylinder, and cube based on size and radius.
    2. Calculate the two possible hole positions (C1, C2) based on the box's axis.
    3. Attempt to insert the cylinder into C1.
    4. Use perception to check if the cylinder actually entered the box.
    5. If not, C1 is the square hole; move the cylinder to C2.
    6. Insert the cube into the square hole, aligning it with the box's long axis.
    7. Use heights that ensure the part's center is below the lid while remaining reachable.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # The box is the largest part (length ~14cm)
        box = max(sc.parts, key=lambda p: p.length)
        if box.length < 0.1:
            return s.fail('perception')
            
        others = [p for p in sc.parts if p is not box]
        if len(others) < 2:
            return s.fail('perception')
        
        # The cylinder is wider than the cube (radius = half-width)
        cyl = max(others, key=lambda p: p.radius)
        cube = min(others, key=lambda p: p.radius)
        
        box_center = box.center
        box_axis = box.axis
        box_length = box.length
        box_top = box.top
        
        # Holes are centered in each half of the lid (approx L/4 from center)
        C1 = (box_center[0] + (box_length / 4) * box_axis[0], 
              box_center[1] + (box_length / 4) * box_axis[1])
        C2 = (box_center[0] - (box_length / 4) * box_axis[0], 
              box_center[1] - (box_length / 4) * box_axis[1])
        
        s.note(box_center=box_center, C1=C1, C2=C2)

    # target_z: Bottom of the part. 
    # Lid top is box_top, thickness is 5mm. Underside is box_top - 0.005.
    # For the center to be below the underside, z_ref + height/2 < box_top - 0.005.
    # Height is ~3cm. z_ref < box_top - 0.020.
    target_z = box_top - 0.022 
    # Hover height: Sufficiently above lid but not too high to cause reachability issues.
    hover_z = box_top + 0.03
    
    round_hole_coords = None

    # --- 2. Handle Cylinder ---
    with step(r, 'insert_cylinder') as s:
        # Try inserting cylinder into C1
        dest_C1 = place_at(C1, z=target_z, hover=hover_z)
        
        # 'mid' grasp is often more reachable than 'top' for this height.
        held, why = pick_for(r, cyl, dest_C1, at='mid')
        if held is None:
            return s.fail(why)
        
        # compliant=True allows it to slide into the bevel
        put(r, held, dest_C1, compliant=True)
        
        # Verify insertion: looks again to see if the cylinder is still on the lid.
        sc_after = see(r)
        # Find any block near C1 that is still high.
        cyl_found = sc_after.find('block', near=C1, within=0.04)
        
        if cyl_found and cyl_found.top > box_top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2, z=target_z, hover=hover_z)
            
            # The part is now resting on the lid (z_ref = box_top)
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
        # Box might have shifted during cylinder insertion.
        sc_final = see(r)
        box_final = max(sc_final.parts, key=lambda p: p.length)
        if box_final is None:
            return s.fail('perception')
            
        box_center_f = box_final.center
        box_axis_f = box_final.axis
        box_length_f = box_final.length
        box_top_f = box_final.top
        box_az_f = math.atan2(box_axis_f[1], box_axis_f[0])
        
        # Determine the square hole location (opposite to round hole).
        # Calculate relative vector from initial center to round hole.
        rel_round = (round_hole_coords[0] - box_center[0], round_hole_coords[1] - box_center[1])
        dist_round = math.sqrt(rel_round[0]**2 + rel_round[1]**2)
        # Square hole direction is opposite.
        sq_dir = (-rel_round[0]/dist_round, -rel_round[1]/dist_round)
        square_hole_coords = (box_center_f[0] + sq_dir[0] * (box_length_f/4), 
                              box_center_f[1] + sq_dir[1] * (box_length_f/4))
        
        # Cube MUST be aligned with box axis to fit through square hole.
        dest_cube = place_at(square_hole_coords, z=box_top_f - 0.022, 
                             hover=box_top_f + 0.03, 
                             orient=('axis', box_az_f))
        
        # Find the remaining block (the cube).
        blocks = [p for p in sc_final.parts if p.kind == 'block' and p is not box_final]
        if not blocks:
            return s.fail('perception')
        
        cube_final = min(blocks, key=lambda p: p.radius)
        
        # Using 'top' grasp for the cube as it is shorter; 'mid' as fallback.
        held, why = pick_for(r, cube_final, dest_cube, at='top')
        if held is None:
            # Try 'mid' if 'top' is unreachable.
            held, why = pick_for(r, cube_final, dest_cube, at='mid')
            if held is None:
                return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None

