from lib3 import *
import math

def run(r, sk):
    """
    Task: Shape Sorter.
    Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    - Cylinder goes into the round hole.
    - Cube goes into the square hole (requires alignment with box axis).
    """

    def get_box_info(sc):
        # The box is the largest block in the scene
        all_parts = sc.all('block')
        if not all_parts:
            return None, None, None, None
        box = max(all_parts, key=lambda p: p.length if p.length else 0)
        L = box.length
        axis = box.axis
        center = box.center
        # Holes are centered in each half of the lid, roughly L/4 from the center
        # The axis is a unit vector in xy.
        C1 = (center[0] + (L/4) * axis[0], center[1] + (L/4) * axis[1])
        C2 = (center[0] - (L/4) * axis[0], center[1] - (L/4) * axis[1])
        az = math.atan2(axis[1], axis[0])
        return box, C1, C2, az

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        box, C1, C2, az = get_box_info(sc)
        if box is None:
            return s.fail('perception')
        
        # Find the two pieces (blocks)
        # Cylinder is wider than the cube (Diam 3.6-4.0 vs Edge 3.0-3.4)
        candidates = [p for p in sc.all('block') if p is not box]
        if len(candidates) < 2:
            return s.fail('perception')
        
        # Sort by radius (cylinder has larger radius)
        candidates.sort(key=lambda p: p.radius if p.radius else 0, reverse=True)
        cyl = candidates[0]
        cube = candidates[1]
        
        s.note(box_center=box.center, box_az=az, C1=C1, C2=C2)

    # 2. Handle Cylinder
    # The cylinder fits in the round hole. We try C1. If it doesn't go in, we move it to C2.
    # Target z is set to 0.02m; the cylinder is ~0.03m high, so it will be inside.
    # Lower z values (like 0.004) might be unreachable for some arm configurations.
    round_hole_coords = None
    with step(r, 'insert_cylinder') as s:
        # Define target: z=0.02 is safe and ensures it is 'inside' (below the lid).
        # hover should be just above the box.top (~0.045).
        dest_C1 = place_at(C1, z=0.02, hover=box.top + 0.02)
        held, why = pick_for(r, cyl, dest_C1)
        if held is None:
            return s.fail(why)
        
        # Use compliant=True to avoid tipping the box if slightly misaligned.
        put(r, held, dest_C1, compliant=True)
        
        # Verify if it went in by looking again
        sc_after = see(r)
        box_a, C1_a, C2_a, az_a = get_box_info(sc_after)
        if box_a is None:
            return s.fail('perception')
        
        # Find the cylinder near the hole.
        # If it is still on top, its top will be > box_a.top.
        cyl_found = sc_after.find('block', near=C1_a, within=0.05)
        if cyl_found and cyl_found.top > box_a.top + 0.01:
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2_a, z=0.02, hover=box_a.top + 0.02)
            held_cyl, why = pick_for(r, cyl_found, dest_C2)
            if held_cyl is None:
                return s.fail(why)
            put(r, held_cyl, dest_C2, compliant=True)
            round_hole_coords = C2_a
        else:
            s.note(status='C1 is round hole')
            round_hole_coords = C1_a

    # 3. Handle Cube
    # The cube goes into the other hole (the square one) and must be aligned with the box.
    with step(r, 'insert_cube') as s:
        sc_final = see(r)
        box_f, C1_f, C2_f, az_f = get_box_info(sc_final)
        if box_f is None:
            return s.fail('perception')

        # Determine square hole coordinates based on which one the cylinder is NOT in.
        dist_C1 = math.dist(round_hole_coords, C1_f)
        dist_C2 = math.dist(round_hole_coords, C2_f)
        square_hole_coords = C2_f if dist_C1 < dist_C2 else C1_f
        
        # Cube needs orientation ('axis', az_f) to align its faces with the box's sides.
        dest_cube = place_at(square_hole_coords, z=0.02, 
                             hover=box_f.top + 0.02, 
                             orient=('axis', az_f))
        
        # Find the cube (the smaller block among the ones not the box)
        blocks = sc_final.all('block')
        cube_candidates = [p for p in blocks if p is not box_f]
        if not cube_candidates:
            return s.fail('perception')
            
        # The cube is the smallest remaining block.
        cube_final = min(cube_candidates, key=lambda p: p.radius if p.radius else 1.0)
        
        held, why = pick_for(r, cube_final, dest_cube)
        if held is None:
            return s.fail(why)
            
        # Compliant=True is essential for the cube to slide into the square hole.
        put(r, held, dest_cube, compliant=True)

    return None

