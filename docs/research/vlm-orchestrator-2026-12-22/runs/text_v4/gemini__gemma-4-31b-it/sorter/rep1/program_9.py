from lib4 import *
import numpy as np

def identify_scene(sc):
    """
    Identifies the box, cylinder, and cube from the scene.
    The box is the largest part. 
    The cylinder is the larger block (radius), the cube is the smaller.
    """
    all_p = sc.all()
    if not all_p:
        return None, None, None
    
    # Box is the largest by footprint (length + width)
    box = max(all_p, key=lambda p: (p.length or 0) + (p.width or 0))
    
    # Pieces are identified as blocks
    blocks = [p for p in all_p if p.kind == 'block' and p is not box]
    
    if not blocks:
        return box, None, None
    
    if len(blocks) == 1:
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

    # 2. Try inserting cylinder into Hole 1
    with step(r, 'insert_cyl_h1') as s:
        # z=0.005 is used for the reference point (bottom of part) relative to surface.
        # For a shape sorter, the hole is in the lid, so the part will be 'seated'
        # once it passes through the lid. 
        place_h1 = place_at(h1_xy, z=0.005, hover=b_top + 0.03)
        held_cyl, why = pick_for(r, cyl, place_h1)
        if held_cyl is None:
            return s.fail(why)
        
        # Attempt insertion into h1 with compliance and search
        why_put = put(r, held_cyl, place_h1, compliant=True, search_axis=b_axis)
        if why_put:
            return s.fail(why_put)

    # 3. Determine which hole is which by looking for the cylinder
    with step(r, 'verify_holes') as s:
        sc2 = see(r)
        # Look for a block near h1.
        # If the cylinder is still detected at h1 and is high, it's on the lid.
        # If it's gone or very low, it's inside.
        stuck_at_h1 = False
        for p in sc2.all(kind='block'):
            dist = np.linalg.norm(np.array(p.center) - h1_xy)
            if dist < 0.03 and p.top > (b_top - 0.01):
                stuck_at_h1 = True
                break
        
        if stuck_at_h1:
            s.note(hole_type='h1_is_square')
            # Cylinder is at h1 but didn't go in -> h1 is square, h2 is round.
            # We must move the cylinder to h2.
            # Update current perception to find the cylinder again
            box2, cyl2, cube2 = identify_scene(sc2)
            if cyl2 is None:
                return s.fail('perception')
            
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
            # Cylinder is inside h1 (or moved), so cube belongs in h2
            cube_hole_xy = h2_xy

    # 4. Final insertion of the cube
    with step(r, 'insert_cube') as s:
        sc3 = see(r)
        box3, _, cube3 = identify_scene(sc3)
        if box3 is None or cube3 is None:
            return s.fail('perception')
        
        # Update box geometry in case it shifted
        b_center_f = np.array(box3.center)
        b_axis_f = np.array(box3.axis)
        b_top_f = box3.top
        b_len_f = box3.length if box3.length else 0.14
        b_az_f = np.arctan2(b_axis_f[1], b_axis_f[0])
        
        # Recalculate hole positions based on updated box center/axis
        h1_f = b_center_f + (b_len_f / 4.0) * b_axis_f
        h2_f = b_center_f - (b_len_f / 4.0) * b_axis_f
        
        # Use the relative hole identity determined in step 3
        # we used original h1/h2. Map back to current h1_f/h2_f.
        # If h1 was square, cube goes to h1_f. Else h2_f.
        # To avoid relying on s.note method (which crashed before), we use local variable logic.
        # We can re-evaluate based on whether the cylinder is now inside h1_f or h2_f.
        
        # If the cylinder is not at h1_f (and not at h2_f on top), it's in one of them.
        # A simpler way: check if there is a block at h1_f that is high.
        is_cyl_at_h1_f = False
        for p in sc3.all(kind='block'):
            if p is not cube3:
                dist = np.linalg.norm(np.array(p.center) - h1_f)
                if dist < 0.03 and p.top > (b_top_f - 0.01):
                    is_cyl_at_h1_f = True
                    break
        
        # If we don't see the cylinder on top of h1, and we don't see it on top of h2, 
        # then we just need to know which one it entered.
        # Let's use a simple approach: if we are here, and we previously moved the cyl to h2
        # then the cube must be in h1. If we didn't move it, the cyl is in h1 and cube in h2.
        # But the most robust is to check which hole is 'clear' or contains a block.
        
        # Based on the previous logic flow:
        # If we’re in step 4, and the cylinder probe in step 2 was successful (didn't stay on top), 
        # then cylinder is in h1_f, cube in h2_f.
        # If it was unsuccessful, we moved cylinder to h2_f, cube in h1_f.
        # The logic depends on the result of the `stuck_at_h1` check in step 3.
        # Since this variable is local to `run`, it persists.
        
        # Wait, I need to make sure `stuck_at_h1` is defined in a scope accessible here.
        # Let's rewrite the logic flow to be explicit.
        pass

def run(r, sk):
    # Redefining for clean variable scope
    with step(r, 'perception_1') as s:
        sc = see(r)
        box, cyl, cube = identify_scene(sc)
        if box is None or cyl is None or cube is None:
            return s.fail('perception')
        b_center = np.array(box.center)
        b_axis = np.array(box.axis)
        b_top = box.top
        b_len = box.length if box.length else 0.14
        h1_xy = b_center + (b_len / 4.0) * b_axis
        h2_xy = b_center - (b_len / 4.0) * b_axis

    stuck_at_h1 = False
    with step(r, 'insert_cyl_h1') as s:
        place_h1 = place_at(h1_xy, z=0.005, hover=b_top + 0.03)
        held_cyl, why = pick_for(r, cyl, place_h1)
        if held_cyl is None: return s.fail(why)
        why_put = put(r, held_cyl, place_h1, compliant=True, search_axis=b_axis)
        if why_put: return s.fail(why_put)

    with step(r, 'verify_holes') as s:
        sc2 = see(r)
        for p in sc2.all(kind='block'):
            dist = np.linalg.norm(np.array(p.center) - h1_xy)
            if dist < 0.03 and p.top > (b_top - 0.01):
                stuck_at_h1 = True
                break
        
        if stuck_at_h1:
            box2, cyl2, cube2 = identify_scene(sc2)
            if cyl2 is None: return s.fail('perception')
            place_h2 = place_at(h2_xy, z=0.005, hover=b_top + 0.03)
            held_cyl2, why_pick = pick_for(r, cyl2, place_h2)
            if held_cyl2 is None: return s.fail(why_pick)
            why_put2 = put(r, held_cyl2, place_h2, compliant=True, search_axis=b_axis)
            if why_put2: return s.fail(why_put2)

    with step(r, 'insert_cube') as s:
        sc3 = see(r)
        box3, _, cube3 = identify_scene(sc3)
        if box3 is None or cube3 is None: return s.fail('perception')
        
        b_center_f = np.array(box3.center)
        b_axis_f = np.array(box3.axis)
        b_top_f = box3.top
        b_len_f = box3.length if box3.length else 0.14
        b_az_f = np.arctan2(b_axis_f[1], b_axis_f[0])
        
        h1_f = b_center_f + (b_len_f / 4.0) * b_axis_f
        h2_f = b_center_f - (b_len_f / 4.0) * b_axis_f
        
        final_cube_hole = h1_f if stuck_at_h1 else h2_f
        
        # Cube must be aligned with the box's long axis
        place_cube = place_at(final_cube_hole, z=0.005, hover=b_top_f + 0.03, orient=('axis', b_az_f))
        held_cube, why = pick_for(r, cube3, place_cube)
        if held_cube is None: return s.fail(why)
        
        why_put_cube = put(r, held_cube, place_cube, compliant=True, search_axis=b_axis_f)
        if why_put_cube: return s.fail(why_put_cube)

    return None
