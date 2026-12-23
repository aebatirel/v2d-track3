from lib4 import *
import numpy as np

def identify_scene(sc):
    """
    Robustly identifies the box, cylinder, and cube.
    The box is always the largest part.
    The cylinder is the larger block, the cube the smaller.
    """
    all_p = sc.all()
    if not all_p:
        return None, None, None
    
    # Box is the largest by footprint
    box = max(all_p, key=lambda p: (p.length or 0) + (p.width or 0))
    
    # Pieces are identified as blocks
    blocks = [p for p in all_p if p.kind == 'block' and p is not box]
    
    if not blocks:
        return box, None, None
    
    if len(blocks) == 1:
        # Only one block remains; determine if it's the cube or cylinder based on radius
        p = blocks[0]
        # Cylinder radius is ~1.8-2.0cm, Cube radius is ~1.5-1.7cm
        if (p.radius or 0) > 0.0175:
            return box, p, None
        else:
            return box, None, p
            
    if len(blocks) >= 2:
        # Sort blocks by radius to distinguish cylinder from cube
        sorted_blocks = sorted(blocks, key=lambda p: p.radius or 0, reverse=True)
        return box, sorted_blocks[0], sorted_blocks[1]
    
    return box, None, None

def run(r, sk):
    """
    Task: Put a cube and a cylinder into a shape-sorter box.
    Cylinder goes into the round hole, cube into the square hole.
    The cube must be aligned with the box's long axis.
    """

    # 1. Initial perception
    with step(r, 'perception_1') as s:
        sc = see(r)
        box, cyl, cube = identify_scene(sc)
        if box is None or cyl is None or cube is None:
            return s.fail('perception')
        
        b_center = np.array(box.center)
        b_axis = np.array(box.axis)
        b_top = box.top
        b_len = box.length if box.length else 0.14
        
        # Define two possible hole locations
        h1_xy = b_center + (b_len / 4.0) * b_axis
        h2_xy = b_center - (b_len / 4.0) * b_axis
        s.note(box_center=box.center, h1=h1_xy, h2=h2_xy)

    # 2. Probe with the cylinder to identify the holes
    # Cylinder is round, so it fits in the round hole.
    with step(r, 'probe_cyl') as s:
        place_h1 = place_at(h1_xy, z=0.005, hover=b_top + 0.03)
        held_cyl, why = pick_for(r, cyl, place_h1)
        if held_cyl is None:
            return s.fail(why)
        
        # Use compliant descent and search to attempt insertion into h1
        why_put = put(r, held_cyl, place_h1, compliant=True, search_axis=b_axis)
        if why_put:
            return s.fail(why_put)

    # 3. Determine which hole is which
    with step(r, 'verify_cyl') as s:
        sc2 = see(r)
        box2, cyl2, cube2 = identify_scene(sc2)
        
        # If cylinder is still detected as a separate block near h1, it's stuck on the lid
        # This means h1 is the square hole and h2 is the round hole.
        if cyl2 is not None and np.linalg.norm(np.array(cyl2.center) - h1_xy) < 0.03:
            s.note(hole_type='h1_is_square')
            # Move cylinder to its correct hole (h2)
            place_h2 = place_at(h2_xy, z=0.005, hover=b_top + 0.03)
            held_cyl2, why_pick = pick_for(r, cyl2, place_h2)
            if held_cyl2 is None:
                return s.fail(why_pick)
            why_put2 = put(r, held_cyl2, place_h2, compliant=True, search_axis=b_axis)
            if why_put2:
                return s.fail(why_put2)
            
            # Now the cube belongs in h1
            cube_hole_xy = h1_xy
        else:
            s.note(hole_type='h1_is_round')
            # Cylinder is inside h1, so the cube belongs in h2
            cube_hole_xy = h2_xy

    # 4. Final insertion of the cube
    with step(r, 'insert_cube') as s:
        sc3 = see(r)
        box3, _, cube3 = identify_scene(sc3)
        if box3 is None or cube3 is None:
            return s.fail('perception')
        
        # Update box geometry to account for shifting
        b_axis_f = np.array(box3.axis)
        b_top_f = box3.top
        b_az_f = np.arctan2(b_axis_f[1], b_axis_f[0])
        
        # The cube hole relative to the current box center
        b_center_f = np.array(box3.center)
        b_len_f = box3.length if box3.length else 0.14
        h1_f = b_center_f + (b_len_f / 4.0) * b_axis_f
        h2_f = b_center_f - (b_len_f / 4.0) * b_axis_f
        
        # Determine final cube hole coordinates
        # We used h1/h2 relative to the original center; map that to the current box
        if 'hole_type' in s.note and s.note['hole_type'] == 'h1_is_square':
            final_cube_hole = h1_f
        else:
            # This is handled by the logic in step 3, but we need the value here
            # Since we can't easily pass variables between steps, we re-derive
            # based on whether the cylinder probe at h1 was successful.
            # If cyl2 was found at h1, it failed.
            # This part of the logic is safer if we check if cyl is still present.
            # Let's use a flag we can access or just re-evaluate from sc3.
            if any(p.kind == 'block' and np.linalg.norm(np.array(p.center) - h1_f) < 0.03 for p in sc3.all()):
                # Cylinder is still on lid at h1? Unlikely given the logic above, but for safety:
                final_cube_hole = h1_f
            else:
                # Check if we previously determined h1 was square
                # We can check the notes of the previous step if available or just rely on logic.
                # Since s is the current step, we can't see s_verify's notes easily.
                # However, let's use the result from the previous step's logic.
                # We'll use a simple check: if the cylinder is not at h1, 
                # then either h1 was round (cyl is inside) or it was moved to h2.
                # If it was moved to h2, the cube is at h1. If it's inside h1, cube is at h2.
                # Let's look at sc3 to see if the cylinder is now at h2.
                cyl_at_h2 = any(p.kind == 'block' and np.linalg.norm(np.array(p.center) - h2_f) < 0.03 for p in sc3.all())
                if cyl_at_h2:
                    final_cube_hole = h1_f
                else:
                    final_cube_hole = h2_f

        # Cube MUST be aligned with the box's long axis to fit the square hole
        place_cube = place_at(final_cube_hole, z=0.005, hover=b_top_f + 0.03, orient=('axis', b_az_f))
        held_cube, why = pick_for(r, cube3, place_cube)
        if held_cube is None:
            return s.fail(why)
        
        # Compliant put with search along box axis to ensure the cube drops in
        why_put_cube = put(r, held_cube, place_cube, compliant=True, search_axis=b_axis_f)
        if why_put_cube:
            return s.fail(why_put_cube)

    return None

