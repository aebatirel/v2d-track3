from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Put a cube and a cylinder into a shape-sorter box.
    The box has a round hole (for cylinder) and a square hole (for cube).
    The cylinder is 2mm wider than the square hole.
    The cube must be aligned with the box's long axis to fit the square hole.
    """

    def get_parts(r):
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return None, None, None, sc
        # Box is the largest block
        box = max(blocks, key=lambda b: b.length if b.length else 0)
        others = [b for b in blocks if b is not box]
        # Cylinder is wider than the cube
        cyl = max(others, key=lambda b: b.radius if b.radius else 0)
        cube = min(others, key=lambda b: b.radius if b.radius else 0)
        return box, cyl, cube, sc

    # 1. Identify parts and plan initial attempt
    with step(r, 'initial_perception') as s:
        box, cyl, cube, sc = get_parts(r)
        if box is None:
            return s.fail('perception')
        
        b_center = np.array(box.center)
        b_axis = np.array(box.axis)
        b_top = box.top
        b_len = box.length if box.length else 0.14
        
        # Hole centers are approximately +/- L/4 from center along long axis
        h1_xy = b_center + (b_len / 4.0) * b_axis
        h2_xy = b_center - (b_len / 4.0) * b_axis
        s.note(box_center=box.center, h1=h1_xy, h2=h2_xy)

    # 2. Try inserting the cylinder into h1 to identify the holes
    with step(r, 'probe_cyl') as s:
        place_h1 = place_at(h1_xy, z=0.01, hover=b_top + 0.02)
        held_cyl, why = pick_for(r, cyl, place_h1)
        if held_cyl is None:
            return s.fail(why)
        
        # Use compliant put to attempt insertion into h1
        why_put = put(r, held_cyl, place_h1, compliant=True, search_axis=b_axis)
        if why_put:
            return s.fail(why_put)

    # 3. Check if the cylinder actually went in
    with step(r, 'check_cyl_in') as s:
        box2, cyl2, cube2, sc2 = get_parts(r)
        # If cylinder is still visible as a separate block, it's on the lid
        # (Box and cube always visible)
        if cyl2 is not None:
            s.note(result='cyl_on_lid')
            # h1 is the square hole; cylinder belongs in h2
            cyl_hole = h2_xy
            cube_hole = h1_xy
            
            # Move cylinder from lid to h2
            with step(r, 'move_cyl_to_h2') as s2:
                place_h2 = place_at(cyl_hole, z=0.01, hover=b_top + 0.02)
                held_cyl2, why_pick = pick_for(r, cyl2, place_h2)
                if held_cyl2 is None:
                    return s2.fail(why_pick)
                why_put2 = put(r, held_cyl2, place_h2, compliant=True, search_axis=b_axis)
                if why_put2:
                    return s2.fail(why_put2)
        else:
            s.note(result='cyl_inside')
            # h1 is the round hole; cylinder is already inside
            cyl_hole = h1_xy
            cube_hole = h2_xy

    # 4. Re-detect the box to account for any shifting
    with step(r, 'final_perception') as s:
        # Fresh look to find the cube and current box position
        box_f, cyl_f, cube_f, sc_f = get_parts(r)
        # we only need the box and the cube now
        if box_f is None or cube_f is None:
            # If cylinder is in, get_parts will return None for cyl_f, but we need box and cube
            # Let's just find the box (largest) and the remaining block (cube)
            sc_f = see(r)
            blocks_f = sc_f.all('block')
            if len(blocks_f) < 2:
                return s.fail('perception')
            box_f = max(blocks_f, key=lambda b: b.length if b.length else 0)
            cube_f = [b for b in blocks_f if b is not box_f][0]

        b_center_f = np.array(box_f.center)
        b_axis_f = np.array(box_f.axis)
        b_top_f = box_f.top
        b_len_f = box_f.length if box_f.length else 0.14
        b_az_f = np.arctan2(b_axis_f[1], b_axis_f[0])
        
        # Map chosen cube hole relative to the new box position
        # We know the cube hole is the one opposite to where the cylinder is.
        # Since we don't know if cylinder is at h1 or h2 in world coords,
        # we calculate the two possible holes for the current box.
        h1_f = b_center_f + (b_len_f / 4.0) * b_axis_f
        h2_f = b_center_f - (b_len_f / 4.0) * b_axis_f
        
        # The cube hole is the one farthest from the cylinder's final position
        # But wait, we know if h1 was round or square.
        # If the first attempt (h1) succeeded, cylinder is in h1_f, cube is in h2_f.
        # If first attempt failed, cylinder is in h2_f, cube is in h1_f.
        # Let's use a flag.
        if 'result' in s.note and s.note['result'] == 'cyl_inside':
            final_cube_hole = h2_f
        elif 'result' in s.note and s.note['result'] == 'cyl_on_lid':
            final_cube_hole = h1_f
        else:
            # fallback: use the one farthest from the probable cylinder position
            # (this part of logic is handled by the notes above)
            # If for some reason notes are missing, this is a risky fallback
            final_cube_hole = h2_f

    # 5. Insert the cube into the square hole
    with step(r, 'insert_cube') as s:
        # Cube MUST be aligned with box's long axis to fit the square hole
        place_cube = place_at(final_cube_hole, z=0.01, hover=b_top_f + 0.02, orient=('axis', b_az_f))
        held_cube, why = pick_for(r, cube_f, place_cube)
        if held_cube is None:
            return s.fail(why)
        
        # Use compliant put and search along the long axis to ensure fit
        why_put = put(r, held_cube, place_cube, compliant=True, search_axis=b_axis_f)
        if why_put:
            return s.fail(why_put)

    return None
