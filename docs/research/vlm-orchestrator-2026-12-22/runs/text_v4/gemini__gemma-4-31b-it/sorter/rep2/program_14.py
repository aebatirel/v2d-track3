from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole for the cylinder and a square hole for the cube.
    
    Strategy:
    1. Use perception to identify the box, cylinder, and cube.
    2. Try inserting the cylinder into the two potential hole locations.
    3. Use a high start height for pick_for to avoid 'later_unreachable' errors, 
       then use r.insert for a compliant descent.
    4. Once the cylinder is in, identify the remaining hole and insert the cube,
       ensuring it is aligned with the box's axis.
    """

    def get_h_fn(z_from, z_to):
        return lambda u: z_from + (z_to - z_from) * u

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        parts = sc.all()
        if len(parts) < 3:
            return s.fail('perception')
        
        # Box is the largest part
        box = max(parts, key=lambda p: p.length)
        others = [p for p in parts if p is not box]
        
        if len(others) < 2:
            return s.fail('perception')
        
        # Identify cylinder as the roundest part
        cyl, cube = None, None
        best_fit = -1
        for p in others:
            res = outline_circle(p)
            if res and res.fit > best_fit:
                best_fit = res.fit
                cyl = p
        
        if cyl is None:
            cyl = max(others, key=lambda p: p.radius)
            cube = [p for p in others if p is not cyl][0]
        else:
            cube = [p for p in others if p is not cyl][0]
            
        s.note(box_id=id(box), cyl_id=id(cyl), cube_id=id(cube))

    # 2. Cylinder Insertion
    cylinder_done = False
    used_hole_idx = -1
    
    # The holes are located at roughly +/- length/4 from the box center along its axis
    for hole_idx in [0, 1]:
        with step(r, f'cylinder_try_{hole_idx}') as s:
            # Refresh perception in case the box shifted
            sc_up = see(r)
            all_p = sc_up.all()
            if not all_p: return s.fail('perception')
            box_curr = max(all_p, key=lambda p: p.length)
            
            # Find cylinder among remaining parts
            others_up = [p for p in all_p if p is not box_curr]
            cyl_curr = None
            if others_up:
                best_f = -1
                for p in others_up:
                    res = outline_circle(p)
                    if res and res.fit > best_f:
                        best_f = res.fit
                        cyl_curr = p
                if cyl_curr is None:
                    cyl_curr = max(others_up, key=lambda p: p.radius)
            
            if cyl_curr is None: return s.fail('perception')

            box_axis = np.array(box_curr.axis)
            box_center = np.array(box_curr.center)
            # Holes are at +/- length/4 from center
            target_hole = box_center + (box_curr.length / 4.0) * box_axis if hole_idx == 0 else box_center - (box_curr.length / 4.0) * box_axis
            
            # Start height for insertion: slightly above the lid to ensure pick_for success
            z_start = box_curr.top + 0.04
            z_floor = 0.004 # Underside of part height when seated
            
            # Use a higher z for pick_for to avoid kinematic 'later_unreachable'
            dest = place_at(target_hole, z=z_start, hover=z_start + 0.05)
            # Using 'mid' instead of 'high' to keep the TCP lower relative to the part
            held, why = pick_for(r, cyl_curr, dest, at='mid')
            if held is None:
                if why == 'unreachable': 
                    s.note(msg=f"Hole {hole_idx} unreachable with mid-grasp, trying next")
                    continue 
                return s.fail(why)
            
            # Move to the start of the insertion
            tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_start]), held.plan.info['turn'])
            r.move_line(tcp_target, R_target, T=1.0)
            
            # Compliant insertion into the hole
            h_fn = get_h_fn(z_start, z_floor)
            seated, offset, worst, searches = r.insert(
                target_hole, z_start, z_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
            )
            
            r.hold(0.3)
            let_go(r, held)
            
            # Verify if the cylinder is likely inside (not visible on top of the lid)
            sc_verify = see(r)
            # A part is considered 'stuck' if it is still clearly visible near the target hole
            is_visible = any(p.kind == 'block' and np.linalg.norm(np.array(p.center) - target_hole) < 0.03 
                             for p in sc_verify.all() if p is not box_curr)
            
            if not is_visible:
                cylinder_done = True
                used_hole_idx = hole_idx
                break
            else:
                s.note(msg="Part likely not inserted, trying other hole")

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
        # Only one part left, that's the cube
        cube_curr = others_up[0]

        box_axis = np.array(box_curr.axis)
        box_center = np.array(box_curr.center)
        box_az = np.arctan2(box_axis[1], box_axis[0])
        
        # Target the hole not used by the cylinder
        hole_idx = 1 if used_hole_idx == 0 else 0
        target_hole = box_center + (box_curr.length / 4.0) * box_axis if hole_idx == 0 else box_center - (box_curr.length / 4.0) * box_axis
        
        z_start = box_curr.top + 0.04
        z_floor = 0.004
        
        # Cube MUST be aligned with the box's long axis to fit the square hole
        dest_cube = place_at(target_hole, z=z_start, hover=z_start + 0.05, orient=('axis', box_az))
        held, why = pick_for(r, cube_curr, dest_cube, at='mid')
        if held is None:
            return s.fail(why)
        
        # Position TCP exactly above the square hole
        tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_start]), held.plan.info['turn'])
        r.move_line(tcp_target, R_target, T=1.0)
        
        # Compliant insertion
        h_fn = get_h_fn(z_start, z_floor)
        seated_cube, offset_cube, worst_cube, searches_cube = r.insert(
            target_hole, z_start, z_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
        )
        
        r.hold(0.3)
        let_go(r, held)

    return None

