from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole (for the cylinder) and a square hole (for the cube).
    Cylinder: Larger diameter, fits only in the round hole.
    Cube: Fits only in the square hole; needs alignment with box sides.
    The box is not fixed, so the robot must be careful not to push it over.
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
    cylinder_inserted = False
    cylinder_used_p1 = False
    
    with step(r, 'cylinder_insertion') as s:
        for attempt in range(2):
            # Update scene to get current box and cylinder positions
            sc_update = see(r)
            parts_update = sc_update.all()
            if not parts_update:
                return s.fail('perception')
            
            # Identify box (still the largest)
            box_curr = sorted(parts_update, key=lambda p: p.length * p.width, reverse=True)[0]
            box_axis = np.array(box_curr.axis)
            box_center = np.array(box_curr.center)
            
            # Identify cylinder (the largest of the remaining parts)
            others_update = [p for p in parts_update if p != box_curr]
            if not others_update:
                return s.fail('perception')
            cylinder_curr = sorted(others_update, key=lambda p: max(p.length, p.width), reverse=True)[0]
            
            # Target hole: p1 (positive axis) on attempt 0, p2 (negative axis) on attempt 1
            target_hole = box_center + (box_curr.length / 4.0) * box_axis if attempt == 0 else box_center - (box_curr.length / 4.0) * box_axis
            
            box_floor = 0.004
            z_insert_start = box_curr.top + 0.01
            h_fn = get_h_fn(z_insert_start, box_floor)
            
            # Place target for picking
            dest = place_at(target_hole, z=box_floor, hover=z_insert_start)
            # Use at='high' to ensure gripper clears the lid
            held, why = pick_for(r, cylinder_curr, dest, at='high')
            if held is None:
                return s.fail(why)
            
            # Approach the hole
            turn = held.plan.info['turn']
            tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_insert_start]), turn)
            r.move_line(tcp_target, R_target, T=1.0)
            
            # Slow, compliant insertion to avoid tipping the box
            seated, offset, worst, searches = r.insert(target_hole, z_insert_start, box_floor, T=4.0, R=R_target, h_fn=h_fn, search_axis=box_axis)
            
            # Verify if part is actually inside (below the lid)
            curr_z = held.where(r)[2]
            if seated and curr_z < 0.03:
                s.note(result=f'attempt_{attempt}_success')
                cylinder_inserted = True
                cylinder_used_p1 = (attempt == 0)
                let_go(r, held)
                break
            else:
                s.note(result=f'attempt_{attempt}_failed')
                # Move cylinder aside to clear workspace for next attempt
                place_aside_dest = place_aside(r, cylinder_curr, dist=0.1)
                if place_aside_dest:
                    put(r, held, place_aside_dest)
                else:
                    let_go(r, held)

        if not cylinder_inserted:
            return s.fail('cylinder_stuck')

    # 3. Cube Insertion
    with step(r, 'cube_insertion') as s:
        # Update scene for final box and cube positions
        sc_final = see(r)
        parts_final = sc_final.all()
        if not parts_final:
            return s.fail('perception')
            
        box_final = sorted(parts_final, key=lambda p: p.length * p.width, reverse=True)[0]
        box_axis_final = np.array(box_final.axis)
        box_center_final = np.array(box_final.center)
        box_az_final = np.arctan2(box_axis_final[1], box_axis_final[0])
        
        # Cube goes into the hole the cylinder didn't use
        cube_hole = box_center_final - (box_final.length / 4.0) * box_axis_final if cylinder_used_p1 else box_center_final + (box_final.length / 4.0) * box_axis_final
        
        # Identify cube (the smaller remaining block)
        others_final = [p for p in parts_final if p != box_final]
        if not others_final:
            return s.fail('perception')
        # Cylinder is already inside or aside; the smallest remaining part is the cube
        cube_curr = sorted(others_final, key=lambda p: max(p.length, p.width))[0]
        
        box_floor = 0.004
        z_insert_start = box_final.top + 0.01
        h_fn = get_h_fn(z_insert_start, box_floor)
        
        # Cube must be aligned with the box sides
        dest_cube = place_at(cube_hole, z=box_floor, hover=z_insert_start, orient=('axis', box_az_final))
        held, why = pick_for(r, cube_curr, dest_cube, at='high')
        if held is None:
            return s.fail(why)
        
        turn = held.plan.info['turn']
        tcp_cube, R_cube = held.tcp_for(np.array([cube_hole[0], cube_hole[1], z_insert_start]), turn)
        r.move_line(tcp_cube, R_cube, T=1.0)
        
        # Compliant insertion
        seated, offset, worst, searches = r.insert(
            cube_hole, 
            z_insert_start, 
            box_floor, 
            T=4.0, 
            R=R_cube, 
            h_fn=h_fn, 
            search_axis=box_axis_final
        )
        
        let_go(r, held)

    return None

