from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Goal: Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    
    Strategy:
    1. Identify the box, cylinder, and cube using size and shape (radius).
    2. Calculate the centers of the two holes on the box lid.
    3. Attempt to insert the cylinder into the first hole.
    4. If the cylinder doesn't fit (stays on the lid), move it to the second hole.
    5. The remaining hole is the square one; insert the cube there, ensuring alignment with the box axis.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        if len(sc.parts) < 3:
            return s.fail('perception')
        
        # The box is the largest part by length
        box = max(sc.parts, key=lambda p: p.length)
        others = [p for p in sc.parts if p is not box]
        if len(others) < 2:
            return s.fail('perception')
        
        # The cylinder is the larger of the two blocks
        cyl = max(others, key=lambda p: p.radius)
        cube = min(others, key=lambda p: p.radius)
        
        box_center = box.center
        box_axis = box.axis
        box_length = box.length
        box_top = box.top
        box_az = math.atan2(box_axis[1], box_axis[0])
        
        # Holes are centered in each half of the lid (approx. L/4 from center)
        C1 = (box_center[0] + (box_length / 4) * box_axis[0], 
              box_center[1] + (box_length / 4) * box_axis[1])
        C2 = (box_center[0] - (box_length / 4) * box_axis[0], 
              box_center[1] - (box_length / 4) * box_axis[1])
        
        s.note(box_center=box_center, box_az=box_az, C1=C1, C2=C2)

    # Target z: The bottom of the part should be just below the lid to count as "inside".
    # Lid is ~4.5cm, thickness 5mm. Setting z to ~3cm ensures it's below the underside.
    # Too low (e.g., 1cm) often causes 'unreachable' errors for the robot arm.
    target_z = box_top - 0.02
    # Hover height: Clear the lid safely.
    hover_z = box_top + 0.05
    
    round_hole_coords = None

    # --- 2. Handle Cylinder ---
    with step(r, 'insert_cylinder') as s:
        dest_C1 = place_at(C1, z=target_z, hover=hover_z)
        
        # Use 'top' grasp to keep the gripper above the part, increasing reachability during insertion.
        held, why = pick_for(r, cyl, dest_C1, at='top')
        if held is None:
            return s.fail(why)
        
        # compliant=True allows for minor misalignments.
        put(r, held, dest_C1, compliant=True)
        
        # Check if the cylinder actually went into the box.
        sc_after = see(r)
        # The cylinder is still on the lid if its top is significantly higher than the lid top.
        cyl_found = sc_after.find('block', near=C1, within=0.05)
        
        if cyl_found and cyl_found.top > box_top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2, z=target_z, hover=hover_z)
            
            # Since it's resting on the lid, its reference point (bottom) is at box_top.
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
        # Recalculate box position/orientation in case it shifted during cylinder insertion.
        sc_final = see(r)
        box_final = max(sc_final.parts, key=lambda p: p.length)
        box_center_f = box_final.center
        box_axis_f = box_final.axis
        box_az_f = math.atan2(box_axis_f[1], box_axis_f[0])
        
        # The cube goes into the hole opposite to the cylinder.
        # Recalculate hole coordinates based on the potentially updated box pose.
        C1_f = (box_center_f[0] + (box_length / 4) * box_axis_f[0], 
                box_center_f[1] + (box_length / 4) * box_axis_f[1])
        C2_f = (box_center_f[0] - (box_length / 4) * box_axis_f[0], 
                box_center_f[1] - (box_length / 4) * box_axis_f[1])
        
        if round_hole_coords == C1:
            square_hole_coords = C2_f
        else:
            square_hole_coords = C1_f
        
        # The cube must be aligned with the box's axis to fit the square hole.
        dest_cube = place_at(square_hole_coords, z=target_z, 
                             hover=hover_z, 
                             orient=('axis', box_az_f))
        
        # Identify the cube among the remaining blocks.
        blocks = [p for p in sc_final.parts if p.kind == 'block' and p is not box_final]
        if not blocks:
            return s.fail('perception')
        
        cube_final = min(blocks, key=lambda p: p.radius)
        
        held, why = pick_for(r, cube_final, dest_cube, at='top')
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None

