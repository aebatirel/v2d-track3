from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole (cylinder) and a square hole (cube).
    The box is not fixed, so we must avoid pushing it too hard to prevent tipping.
    """
    
    def get_h_fn(z_from, z_to):
        return lambda u: z_from + (z_to - z_from) * u

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Box is significantly larger than the pieces
        box = None
        others = []
        for p in all_parts:
            if p.length > 0.10:
                box = p
            else:
                others.append(p)
        
        if box is None or len(others) < 2:
            return s.fail('perception')
        
        # Distinguish cylinder and cube.
        # Cylinder is round (higher fit with outline_circle) and slightly larger diameter.
        cylinder, cube = None, None
        best_fit = -1
        for p in others:
            res = outline_circle(p)
            if res and res.fit > best_fit:
                best_fit = res.fit
                cylinder = p
        
        # The one that isn't the cylinder is the cube
        for p in others:
            if p is not cylinder:
                cube = p
                break
        
        if cylinder is None or cube is None:
            return s.fail('perception')
        
        s.note(box_kind=box.kind, cyl_kind=cylinder.kind, cube_kind=cube.kind)

    # 2. Cylinder Insertion
    cylinder_inserted = False
    cylinder_used_h1 = False
    
    with step(r, 'cylinder_insertion') as s:
        # Try the two holes.
        for attempt in range(2):
            # Re-see to handle any shift in the box
            sc_up = see(r)
            parts_up = sc_up.all()
            if not parts_up: return s.fail('perception')
            
            # Find box and cylinder again
            box_curr = None
            cylinder_curr = None
            for p in parts_up:
                if p.length > 0.10: box_curr = p
            if box_curr is None: return s.fail('perception')
            
            others_up = [p for p in parts_up if p is not box_curr]
            if not others_up: return s.fail('perception')
            
            # Re-identify cylinder (largest among the small pieces)
            cylinder_curr = sorted(others_up, key=lambda p: max(p.length, p.width), reverse=True)[0]
            
            box_axis = np.array(box_curr.axis)
            box_center = np.array(box_curr.center)
            
            # Hole positions are approx L/4 from center along long axis
            target_hole = box_center + (box_curr.length / 4.0) * box_axis if attempt == 0 else box_center - (box_curr.length / 4.0) * box_axis
            
            box_floor = 0.004
            z_insert_start = box_curr.top + 0.01
            h_fn = get_h_fn(z_insert_start, box_floor)
            
            # Use 'high' to keep the gripper away from the lid
            dest = place_at(target_hole, z=box_floor, hover=z_insert_start)
            held, why = pick_for(r, cylinder_curr, dest, at='high')
            if held is None:
                return s.fail(why)
            
            # Align the TCP above the hole
            turn = held.plan.info['turn']
            tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_insert_start]), turn)
            r.move_line(tcp_target, R_target, T=1.0)
            
            # Compliant insertion. 
            # We use a shorter T and a small search to avoid knocking the box over.
            seated, offset, worst, searches = r.insert(
                target_hole, z_insert_start, box_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
            )
            
            if seated:
                s.note(result=f'attempt_{attempt}_success')
                cylinder_inserted = True
                cylinder_used_h1 = (attempt == 0)
                let_go(r, held)
                break
            else:
                s.note(result=f'attempt_{attempt}_failed')
                # Lift up and move aside to avoid blocking
                r.lift(0.05, R_target, T=1.0)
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
            
        box_final = None
        for p in parts_final:
            if p.length > 0.10: box_final = p
        if box_final is None: return s.fail('perception')
            
        box_axis_f = np.array(box_final.axis)
        box_center_f = np.array(box_final.center)
        box_az_f = np.arctan2(box_axis_f[1], box_axis_f[0])
        
        # Cube goes into the hole the cylinder didn't use
        cube_hole = box_center_f - (box_final.length / 4.0) * box_axis_f if cylinder_used_h1 else box_center_f + (box_final.length / 4.0) * box_axis_f
        
        # Find cube (the smaller remaining block)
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
            T=3.0, 
            R=R_cube, 
            h_fn=h_fn, 
            search_axis=box_axis_f
        )
        
        let_go(r, held)

    return None

