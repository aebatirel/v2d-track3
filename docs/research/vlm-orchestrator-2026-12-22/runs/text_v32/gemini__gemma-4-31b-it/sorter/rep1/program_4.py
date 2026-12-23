from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Shape Sorter.
    Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    - Cylinder goes into the round hole.
    - Cube goes into the square hole (requires alignment with box axis).
    """

    def get_box_and_holes(sc):
        # The box is the largest part in the scene
        all_parts = sc.all()
        if not all_parts:
            return None, None, None, None
        box = max(all_parts, key=lambda p: p.length if p.length else 0)
        L = box.length
        axis = box.axis
        center = box.center
        # Holes are centered in each half of the lid, L/4 from center
        C1 = (center[0] + (L/4) * axis[0], center[1] + (L/4) * axis[1])
        C2 = (center[0] - (L/4) * axis[0], center[1] - (L/4) * axis[1])
        return box, C1, C2, axis

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        box, C1, C2, axis = get_box_and_holes(sc)
        if box is None:
            return s.fail('perception')
        
        candidates = [p for p in sc.all() if p is not box]
        if len(candidates) < 2:
            return s.fail('perception')
        
        # Cylinder: 3.6-4.0 cm, Cube: 3.0-3.4 cm. 
        # Radius is used as a proxy for width.
        candidates.sort(key=lambda p: p.radius if p.radius else 0, reverse=True)
        cyl = candidates[0]
        cube = candidates[1]
        
        s.note(box_center=box.center, box_axis=axis, C1=C1, C2=C2)

    # 2. Handle Cylinder
    # Try C1 first. If it doesn't go in, it's the square hole; the round one is C2.
    round_hole_coords = None
    with step(r, 'insert_cylinder') as s:
        # Try C1
        dest_cyl = place_at(C1, z=0.004)
        held, why = pick_for(r, cyl, dest_cyl)
        if held is None:
            return s.fail(why)
        
        put(r, held, dest_cyl, compliant=True)
        
        # Check if it went in by looking at height
        sc_after = see(r)
        box_after, C1_after, C2_after, axis_after = get_box_and_holes(sc_after)
        # Find the block near C1. If it's sitting on top, its top > box_after.top.
        # If it's inside, its top <= box_after.top.
        cyl_found = sc_after.find('block', near=C1_after)
        
        if cyl_found is None or cyl_found.top < box_after.top + 0.005:
            # Cylinder is inside! C1 is the round hole.
            round_hole_coords = 1 # Index for C1
            s.note(hole_found='C1')
        else:
            # C1 is square hole, cylinder is sitting on top.
            s.note(hole_found='C2', action='retry_C2')
            # Pick it up again and move to C2
            dest_cyl_C2 = place_at(C2_after, z=0.004)
            held, why = pick_for(r, cyl_found, dest_cyl_C2)
            if held is None:
                return s.fail(why)
            put(r, held, dest_cyl_C2, compliant=True)
            round_hole_coords = 2 # Index for C2

    # 3. Handle Cube
    with step(r, 'insert_cube') as s:
        sc_final = see(r)
        box_final, C1_final, C2_final, axis_final = get_box_and_holes(sc_final)
        if box_final is None:
            return s.fail('perception')

        # Determine square hole based on round hole result
        square_hole_coords = C2_final if round_hole_coords == 1 else C1_final
        
        # Convert box axis vector to azimuth for 'axis' orientation
        # orient=('axis', az) requires a scalar azimuth in radians
        az_final = np.arctan2(axis_final[1], axis_final[0])
        
        dest_cube = place_at(square_hole_coords, z=0.004, orient=('axis', float(az_final)))
        
        # Find the cube (the block that isn't the box and isn't the cylinder)
        blocks = sc_final.all('block')
        # The cube is the one with the smaller radius among the non-box blocks
        cube_candidates = [p for p in blocks if p is not box_final]
        if not cube_candidates:
            return s.fail('perception')
        cube_final = min(cube_candidates, key=lambda p: p.radius if p.radius else 1.0)
        
        held, why = pick_for(r, cube_final, dest_cube)
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None

ACTION: TEST
