from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole (for the cylinder) and a square hole (for the cube).
    Cylinder: Diameter 3.6-4.0 cm.
    Cube: Edge 3.0-3.4 cm.
    Box: Lid top ~4.5 cm. Holes centered in each half along the long axis.
    """
    
    # --- Helper functions ---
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
        
        # Cylinder is wider than the cube
        p_a, p_b = others[0], others[1]
        size_a = max(p_a.length, p_a.width)
        size_b = max(p_b.length, p_b.width)
        if size_a > size_b:
            cylinder, cube = p_a, p_b
        else:
            cylinder, cube = p_b, p_a
        
        s.note(box_kind=box.kind, cyl_kind=cylinder.kind, cube_kind=cube.kind)

    # 2. Cylinder Insertion
    # We need to find which hole is the round one.
    with step(r, 'cylinder_insertion') as s:
        box_axis = np.array(box.axis)
        box_center = np.array(box.center)
        # Candidates for holes: +/- L/4 from center along axis
        p1 = box_center + (box.length / 4.0) * box_axis
        p2 = box_center - (box.length / 4.0) * box_axis
        
        box_floor = 0.004
        z_insert_start = box.top + 0.02
        h_fn = get_h_fn(z_insert_start, box_floor)
        
        # Pick cylinder for p1 first
        dest_p1 = place_at(p1, z=box_floor, hover=z_insert_start)
        held, why = pick_for(r, cylinder, dest_p1)
        if held is None:
            return s.fail(why)
        
        # Move to start position and attempt insertion
        turn = held.plan.info['turn']
        tcp_p1, R_p1 = held.tcp_for(np.array([p1[0], p1[1], z_insert_start]), turn)
        r.move_line(tcp_p1, R_p1, T=1.0)
        
        seated, offset, worst, searches = r.insert(p1, z_insert_start, box_floor, T=2.0, R=R_p1, h_fn=h_fn, search_axis=box_axis)
        
        if seated:
            s.note(result='p1_is_round')
            cylinder_used_p1 = True
        else:
            s.note(result='p1_failed_trying_p2')
            # Lift back up and try p2
            r.lift(0.05, R_p1, T=0.5)
            tcp_p2, R_p2 = held.tcp_for(np.array([p2[0], p2[1], z_insert_start]), turn)
            r.move_line(tcp_p2, R_p2, T=1.0)
            seated, offset, worst, searches = r.insert(p2, z_insert_start, box_floor, T=2.0, R=R_p2, h_fn=h_fn, search_axis=box_axis)
            
            if not seated:
                let_go(r, held)
                return s.fail('cylinder_stuck')
            cylinder_used_p1 = False
        
        let_go(r, held)

    # 3. Update Box Position
    # The box may have shifted during the first insertion.
    with step(r, 'update_box') as s:
        sc = see(r)
        # Find the box again (largest block)
        all_parts = sc.all()
        if not all_parts:
            return s.fail('perception')
        box = sorted(all_parts, key=lambda p: p.length * p.width, reverse=True)[0]
        
        box_axis = np.array(box.axis)
        box_center = np.array(box.center)
        box_az = np.arctan2(box_axis[1], box_axis[0])
        
        p1_new = box_center + (box.length / 4.0) * box_axis
        p2_new = box_center - (box.length / 4.0) * box_axis
        
        cube_hole = p2_new if cylinder_used_p1 else p1_new
        z_insert_start = box.top + 0.02

    # 4. Cube Insertion
    with step(r, 'cube_insertion') as s:
        # The cube must be aligned with the box's sides.
        # orient=('axis', box_az) aligns the cube's long axis with the box's long axis.
        dest_cube = place_at(cube_hole, z=0.004, hover=z_insert_start, orient=('axis', box_az))
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        # Move to start height
        turn = held.plan.info['turn']
        tcp_cube, R_cube = held.tcp_for(np.array([cube_hole[0], cube_hole[1], z_insert_start]), turn)
        r.move_line(tcp_cube, R_cube, T=1.0)
        
        # Use the same linear height function for compliant insertion
        h_fn = get_h_fn(z_insert_start, 0.004)
        seated, offset, worst, searches = r.insert(
            cube_hole, 
            z_insert_start, 
            0.004, 
            T=2.0, 
            R=R_cube, 
            h_fn=h_fn, 
            search_axis=box_axis
        )
        
        if not seated:
            s.note(result='cube_not_seated')
            
        let_go(r, held)

    return None

