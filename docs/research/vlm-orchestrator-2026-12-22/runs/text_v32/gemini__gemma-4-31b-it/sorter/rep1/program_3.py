from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Shape Sorter.
    Put a cube and a cylinder into a toy shape-sorter box through their respective holes.
    - Cylinder goes into the round hole.
    - Cube goes into the square hole (requires alignment with box axis).
    """

    # 1. Perception: Identify the box, cube, and cylinder
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if not all_parts:
            return s.fail('perception')
        
        # The box is the largest part in the scene
        box = max(all_parts, key=lambda p: p.length if p.length else 0)
        
        # Filter out the box to find the pieces
        candidates = [p for p in all_parts if p is not box]
        if len(candidates) < 2:
            return s.fail('perception')
        
        # The cylinder is wider than the cube
        # Cylinder: 3.6-4.0 cm, Cube: 3.0-3.4 cm
        candidates.sort(key=lambda p: p.radius if p.radius else 0, reverse=True)
        cyl = candidates[0]
        cube = candidates[1]
        
        # Box geometry for hole estimation
        L = box.length
        axis = box.axis
        center = box.center
        # Holes are centered in each half of the lid, roughly L/4 from center
        C1 = (center[0] + (L/4) * axis[0], center[1] + (L/4) * axis[1])
        C2 = (center[0] - (L/4) * axis[0], center[1] - (L/4) * axis[1])
        
        s.note(box_center=center, box_axis=axis, C1=C1, C2=C2)

    # 2. Identify the round hole by probing with the cylinder
    # The cylinder only fits in the round hole.
    with step(r, 'probe_holes') as s:
        # Use place_at for the destination, compliant=True for the put action
        dest_probe = place_at(C1, z=0.004)
        
        held, why = pick_for(r, cyl, dest_probe)
        if held is None:
            return s.fail(why)
        
        # Attempt to put cylinder in C1
        put(r, held, dest_probe, compliant=True)
        
        # Look again to see if it went in
        sc_after = see(r)
        # If C1 is the round hole, the cylinder should be inside the box (hidden or very low)
        # The box lid is 4.4-4.7 cm high.
        cyl_at_C1 = sc_after.find('block', near=C1)
        
        if cyl_at_C1 is None or cyl_at_C1.top < box.top - 0.01:
            # Successfully inserted into C1
            round_hole_idx = 1
            square_hole_idx = 2
            cyl_done = True
        else:
            # C1 is the square hole; cylinder is sitting on top
            round_hole_idx = 2
            square_hole_idx = 1
            cyl_done = False
        
        s.note(round_hole_idx=round_hole_idx, square_hole_idx=square_hole_idx, cyl_done=cyl_done)

    # 3. Ensure cylinder is in the round hole
    if not cyl_done:
        with step(r, 'insert_cylinder') as s:
            # Re-scan to update positions in case the box shifted
            sc_current = see(r)
            box_cur = max(sc_current.all(), key=lambda p: p.length if p.length else 0)
            L_cur = box_cur.length
            axis_cur = box_cur.axis
            center_cur = box_cur.center
            
            C1_cur = (center_cur[0] + (L_cur/4) * axis_cur[0], center_cur[1] + (L_cur/4) * axis_cur[1])
            C2_cur = (center_cur[0] - (L_cur/4) * axis_cur[0], center_cur[1] - (L_cur/4) * axis_cur[1])
            
            # Round hole is C2 based on probe result
            actual_round = C2_cur if round_hole_idx == 2 else C1_cur
            dest_cyl = place_at(actual_round, z=0.004)
            
            # Pick cylinder from its current position (likely on top of C1)
            cyl_cur = sc_current.find('block', near=C1)
            if cyl_cur is None:
                # Fallback to finding any block near the box
                cyl_cur = sc_current.find('block', near=center_cur)
                if cyl_cur is None:
                    return s.fail('perception')
            
            held, why = pick_for(r, cyl_cur, dest_cyl)
            if held is None:
                return s.fail(why)
            
            put(r, held, dest_cyl, compliant=True)

    # 4. Insert the cube into the square hole
    with step(r, 'insert_cube') as s:
        sc_final = see(r)
        box_final = max(sc_final.all(), key=lambda p: p.length if p.length else 0)
        L_f = box_final.length
        axis_f = box_final.axis
        center_f = box_final.center
        
        C1_f = (center_f[0] + (L_f/4) * axis_f[0], center_f[1] + (L_f/4) * axis_f[1])
        C2_f = (center_f[0] - (L_f/4) * axis_f[0], center_f[1] - (L_f/4) * axis_f[1])
        
        # Match the identified square hole index
        actual_square = C1_f if square_hole_idx == 1 else C2_f
        
        # Cube requires alignment with the box's sides (long axis)
        dest_cube = place_at(actual_square, z=0.004, orient=('axis', axis_f))
        
        # Find the cube (smallest block)
        blocks = sc_final.all('block')
        if not blocks:
            return s.fail('perception')
        cube_final = min(blocks, key=lambda p: p.radius if p.radius else 1.0)
        
        held, why = pick_for(r, cube_final, dest_cube)
        if held is None:
            return s.fail(why)
            
        put(r, held, dest_cube, compliant=True)

    return None

