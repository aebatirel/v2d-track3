from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole for the cylinder and a square hole for the cube.
    The box is not fixed; we must avoid pushing it over.
    """

    def get_h_fn(z_from, z_to):
        return lambda u: z_from + (z_to - z_from) * u

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        parts = sc.all()
        if len(parts) < 3:
            return s.fail('perception')
        
        # The box is the largest part by length
        box = max(parts, key=lambda p: p.length)
        others = [p for p in parts if p is not box]
        
        if len(others) < 2:
            return s.fail('perception')
        
        # Cylinder is rounder and generally larger than the cube
        cyl, cube = None, None
        best_fit = -1
        for p in others:
            res = outline_circle(p)
            if res and res.fit > best_fit:
                best_fit = res.fit
                cyl = p
        
        if cyl is None:
            # Fallback to radius
            cyl = max(others, key=lambda p: p.radius)
            cube = [p for p in others if p is not cyl][0]
        else:
            cube = [p for p in others if p is not cyl][0]
            
        s.note(box_id=id(box), cyl_id=id(cyl), cube_id=id(cube))

    # 2. Cylinder Insertion
    # The round hole is at one of the two ends of the box.
    # We try one end; if the part doesn't seat, we try the other.
    cylinder_done = False
    used_hole_idx = -1
    
    for hole_idx in [0, 1]:
        with step(r, f'cylinder_try_{hole_idx}') as s:
            # Re-perceive box to handle shift
            sc_up = see(r)
            all_p = sc_up.all()
            if not all_p: return s.fail('perception')
            box_curr = max(all_p, key=lambda p: p.length)
            
            # Re-find cylinder
            others_up = [p for p in all_p if p is not box_curr]
            cyl_curr = None
            if others_up:
                # The one with the larger radius among the remaining small ones
                cyl_curr = max(others_up, key=lambda p: p.radius)
            if cyl_curr is None: return s.fail('perception')

            # Calculate target hole center
            box_axis = np.array(box_curr.axis)
            box_center = np.array(box_curr.center)
            target_hole = box_center + (box_curr.length / 4.0) * box_axis if hole_idx == 0 else box_center - (box_curr.length / 4.0) * box_axis
            
            # Insertion Z coordinates
            z_start = box_curr.top + 0.01
            z_floor = 0.004 # Standard floor height for the box
            h_fn = get_h_fn(z_start, z_floor)
            
            # Plan high grasp to avoid hitting the lid during approach
            dest = place_at(target_hole, z=z_floor, hover=z_start + 0.02)
            held, why = pick_for(r, cyl_curr, dest, at='high')
            if held is None:
                if why == 'unreachable': continue # Try other hole
                return s.fail(why)
            
            # Align carefully above the hole
            tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_start]), held.plan.info['turn'])
            r.move_line(tcp_target, R_target, T=1.0)
            
            # Compliant insertion
            # The round hole is wider than the square one, but still requires alignment
            seated, offset, worst, searches = r.insert(
                target_hole, z_start, z_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
            )
            
            r.hold(0.3)
            let_go(r, held)
            
            # Check if it's actually inside. 
            # If it's still visible and 'block' kind, it's likely sitting on top.
            sc_verify = see(r)
            # A piece inside the box should no longer be seen as a separate block near the hole
            is_visible = any(p.kind == 'block' and np.linalg.norm(np.array(p.center) - target_hole) < 0.03 for p in sc_verify.all() if p is not box_curr)
            
            if seated and not is_visible:
                cylinder_done = True
                used_hole_idx = hole_idx
                break
            else:
                s.note(seated=seated, visible=is_visible, msg="Not seated or still visible")
                # If it didn't go in, it might be the wrong hole or a miss.
                # Since it's the cylinder, it fits the round hole easily.
                # If it's not in, we try the other hole.

    if not cylinder_done:
        return 'cylinder_stuck'

    # 3. Cube Insertion
    with step(r, 'cube_insertion') as s:
        sc_up = see(r)
        all_p = sc_up.all()
        if not all_p: return s.fail('perception')
        box_curr = max(all_p, key=lambda p: p.length)
        
        others_up = [p for p in all_p if p is not box_curr]
        if not others_up: return s.fail('perception')
        # The remaining small piece is the cube
        cube_curr = others_up[0]

        box_axis = np.array(box_curr.axis)
        box_center = np.array(box_curr.center)
        box_az = np.arctan2(box_axis[1], box_axis[0])
        
        # Use the other hole
        hole_idx = 1 if used_hole_idx == 0 else 0
        target_hole = box_center + (box_curr.length / 4.0) * box_axis if hole_idx == 0 else box_center - (box_curr.length / 4.0) * box_axis
        
        z_start = box_curr.top + 0.01
        z_floor = 0.004
        h_fn = get_h_fn(z_start, z_floor)
        
        # Cube MUST be aligned with the box's long axis to fit into the square hole
        dest_cube = place_at(target_hole, z=z_floor, hover=z_start + 0.02, orient=('axis', box_az))
        held, why = pick_for(r, cube_curr, dest_cube, at='high')
        if held is None:
            return s.fail(why)
        
        # Align TCP above the square hole
        tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_start]), held.plan.info['turn'])
        r.move_line(tcp_target, R_target, T=1.0)
        
        # Compliant insertion into the square hole
        # Searching along the box axis is key for the square hole
        seated_cube, offset_cube, worst_cube, searches_cube = r.insert(
            target_hole, z_start, z_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
        )
        
        r.hold(0.3)
        let_go(r, held)

    return None

