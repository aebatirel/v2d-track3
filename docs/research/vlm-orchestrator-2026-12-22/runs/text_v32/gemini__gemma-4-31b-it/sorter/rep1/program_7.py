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
        # The box is the largest object in the scene (around 14cm length).
        # We look across all parts because it might be classified as 'block' or 'lid'.
        if not sc.parts:
            return None, None, None, None
        
        # Sort parts by length to find the box.
        box = max(sc.parts, key=lambda p: p.length if p.length else 0)
        if box.length < 0.10: # Sanity check for box size
            return None, None, None, None
            
        L = box.length
        axis = box.axis
        center = box.center
        
        # Holes are centered in each half of the lid, roughly L/4 from the center along the axis.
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
        
        # Find the two pieces. They are smaller blocks.
        # Cylinder (diam 3.6-4.0) is wider than Cube (edge 3.0-3.4).
        candidates = [p for p in sc.parts if p is not box and (p.kind == 'block' or p.kind == 'cylinder')]
        if len(candidates) < 2:
            # Fallback: any part that isn't the box.
            candidates = [p for p in sc.parts if p is not box]
            if len(candidates) < 2:
                return s.fail('perception')
        
        # Identify cylinder and cube by radius/width.
        candidates.sort(key=lambda p: p.radius if p.radius else 0, reverse=True)
        cyl = candidates[0]
        cube = candidates[1]
        
        s.note(box_center=box.center, box_az=az, C1=C1, C2=C2)

    # 2. Handle Cylinder
    # The cylinder fits only in the round hole. We try C1 first.
    round_hole_coords = None
    with step(r, 'insert_cylinder') as s:
        # Target z is set to 0.02m; the cylinder is ~0.03m high, so it will be inside.
        dest_C1 = place_at(C1, z=0.02, hover=box.top + 0.02)
        held, why = pick_for(r, cyl, dest_C1)
        if held is None:
            return s.fail(why)
        
        # Use compliant=True to avoid tipping the box.
        put(r, held, dest_C1, compliant=True)
        
        # Verify if it went in by looking again.
        sc_after = see(r)
        box_a, C1_a, C2_a, az_a = get_box_info(sc_after)
        if box_a is None:
            return s.fail('perception')
        
        # Find the cylinder near C1. If it's on top, its 'top' will be higher than box_a.top.
        cyl_found = sc_after.find('block', near=C1_a, within=0.05)
        if cyl_found and cyl_found.top > box_a.top + 0.01:
            # C1 is the square hole; cylinder is sitting on top. Move it to C2.
            s.note(status='C1 is square hole, moving cylinder to C2')
            dest_C2 = place_at(C2_a, z=0.02, hover=box_a.top + 0.02)
            held_cyl, why = pick_for(r, cyl_found, dest_C2)
            if held_cyl is None:
                return s.fail(why)
            put(r, held_cyl, dest_C2, compliant=True)
            round_hole_coords = C2_a
        else:
            # C1 is the round hole.
            s.note(status='C1 is round hole')
            round_hole_coords = C1_a

    # 3. Handle Cube
    # The cube goes into the square hole (the one the cylinder is NOT in).
    with step(r, 'insert_cube') as s:
        sc_final = see(r)
        box_f, C1_f, C2_f, az_f = get_box_info(sc_final)
        if box_f is None:
            return s.fail('perception')

        # Determine square hole coordinates.
        dist_C1 = math.dist(round_hole_coords, C1_f)
        dist_C2 = math.dist(round_hole_coords, C2_f)
        square_hole_coords = C2_f if dist_C1 < dist_C2 else C1_f
        
        # Cube needs orientation ('axis', az_f) to align its faces with the box's sides.
        dest_cube = place_at(square_hole_coords, z=0.02, 
                             hover=box_f.top + 0.02, 
                             orient=('axis', az_f))
        
        # Find the cube (the remaining block that is not the box).
        blocks = [p for p in sc_final.parts if p is not box_f]
        if not blocks:
            return s.fail('perception')
            
        # The cube is the smaller one.
        cube_final = min(blocks, key=lambda p: p.radius if p.radius else 1.0)
        
        held, why = pick_for(r, cube_final, dest_cube)
        if held is None:
            return s.fail(why)
            
        # Use compliant=True to help the cube slide into the square hole.
        put(r, held, dest_cube, compliant=True)

    return None

