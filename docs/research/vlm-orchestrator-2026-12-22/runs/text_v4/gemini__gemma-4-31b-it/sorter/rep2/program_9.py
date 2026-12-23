from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole (for the cylinder) and a square hole (for the cube).
    Cylinder: Larger diameter, fits only in the round hole.
    Cube: Fits only in the square hole; needs alignment with box sides.
    """
    
    def get_h_fn(z_from, z_to):
        return lambda u: z_from + (z_to - z_from) * u

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Box is the largest by footprint
        sorted_parts = sorted(all_parts, key=lambda p: p.length * p.width, reverse=True)
        box = sorted_parts[0]
        others = sorted_parts[1:]
        
        if len(others) < 2:
            return s.fail('perception')
        
        # Cylinder is wider than the cube (Cyl: 3.6-4.0cm, Cube: 3.0-3.4cm)
        p_a, p_b = others[0], others[1]
        size_a = max(p_a.length, p_a.width)
        size_b = max(p_b.length, p_b.width)
        if size_a > size_b:
            cylinder, cube = p_a, p_b
        else:
            cylinder, cube = p_b, p_a
        
        s.note(box_kind=box.kind, cyl_kind=cylinder.kind, cube_kind=cube.kind)

    # 2. Cylinder Insertion
    # We don't know which hole is round. Try one, if it doesn't seat, it's the square one.
    cylinder_inserted = False
    cylinder_used_h1 = False
    
    with step(r, 'cylinder_insertion') as s:
        for attempt in range(2):
            # Re-see to get current positions (box might have shifted)
            sc_up = see(r)
            parts_up = sc_up.all()
            if not parts_up: return s.fail('perception')
            
            # Box is still the largest
            box_curr = sorted(parts_up, key=lambda p: p.length * p.width, reverse=True)[0]
            box_axis = np.array(box_curr.axis)
            box_center = np.array(box_curr.center)
            
            # Cylinder is the largest of the remaining
            others_up = [p for p in parts_up if p is not box_curr]
            if not others_up: return s.fail('perception')
            cylinder_curr = sorted(others_up, key=lambda p: max(p.length, p.width), reverse=True)[0]
            
            # Hole targets: +/- L/4 from center along the long axis
            target_hole = box_center + (box_curr.length / 4.0) * box_axis if attempt == 0 else box_center - (box_curr.length / 4.0) * box_axis
            
            box_floor = 0.004
            z_insert_start = box_curr.top + 0.01
            h_fn = get_h_fn(z_insert_start, box_floor)
            
            # Use 'high' to ensure the gripper clears the lid during insertion
            dest = place_at(target_hole, z=box_floor, hover=z_insert_start)
            held, why = pick_for(r, cylinder_curr, dest, at='high')
            if held is None:
                return s.fail(why)
            
            # Align to target before inserting
            turn = held.plan.info['turn']
            tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_insert_start]), turn)
            r.move_line(tcp_target, R_target, T=1.0)
            
            # Compliant insertion. The cylinder only fits in the round hole.
            seated, offset, worst, searches = r.insert(target_hole, z_insert_start, box_floor, T=4.0, R=R_target, h_fn=h_fn, search_axis=box_axis)
            
            # Check if it actually went in (seated or significantly lower than start)
            curr_z = held.where(r)[2]
            if seated or curr_z < (box_curr.top + 0.005):
                s.note(result=f'attempt_{attempt}_success')
                cylinder_inserted = True
                cylinder_used_h1 = (attempt == 0)
                let_go(r, held)
                break
            else:
                s.note(result=f'attempt_{attempt}_failed')
                # Move cylinder aside so it doesn't block the cube or stay on the lid
                place_aside_dest = place_aside(r, cylinder_curr, dist=0.1)
                if place_aside_dest:
                    put(r, held, place_aside_dest)
                else:
                    let_go(r, held)

        if not cylinder_inserted:
            return s.fail('cylinder_stuck')

    # 3. Cube Insertion
    with step(r, 'cube_insertion') as s:
        sc_final = see(r)
        parts_final = sc_final.all()
        if not parts_final: return s.fail('perception')
            
        box_final = sorted(parts_final, key=lambda p: p.length * p.width, reverse=True)[0]
        box_axis_f = np.array(box_final.axis)
        box_center_f = np.array(box_final.center)
        box_az_f = np.arctan2(box_axis_f[1], box_axis_f[0])
        
        # Cube goes into the hole the cylinder didn't use
        cube_hole = box_center_f - (box_final.length / 4.0) * box_axis_f if cylinder_used_h1 else box_center_f + (box_final.length / 4.0) * box_axis_f
        
        # Find cube (the smaller remaining part)
        others_final = [p for p in parts_final if p is not box_final]
        if not others_final: return s.fail('perception')
        cube_curr = sorted(others_final, key=lambda p: max(p.length, p.width))[0]
        
        box_floor = 0.004
        z_insert_start = box_final.top + 0.01
        h_fn = get_h_fn(z_insert_start, box_floor)
        
        # Cube MUST be aligned with box sides for the square hole
        dest_cube = place_at(cube_hole, z=box_floor, hover=z_insert_start, orient=('axis', box_az_f))
        held, why = pick_for(r, cube_curr, dest_cube, at='high')
        if held is None:
            return s.fail(why)
        
        turn_cube = held.plan.info['turn']
        tcp_cube, R_cube = held.tcp_for(np.array([cube_hole[0], cube_hole[1], z_insert_start]), turn_cube)
        r.move_line(tcp_cube, R_cube, T=1.0)
        
        # Compliant insertion
        seated_cube, offset_cube, worst_cube, searches_cube = r.insert(
            cube_hole, 
            z_insert_start, 
            box_floor, 
            T=4.0, 
            R=R_cube, 
            h_fn=h_fn, 
            search_axis=box_axis_f
        )
        
        let_go(r, held)

    return None

