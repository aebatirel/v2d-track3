from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole (for the cylinder) and a square hole (for the cube).
    Holes are centered in each half of the box's lid along its long axis.
    """
    
    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Box is the largest part by footprint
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

    # 2. Cylinder Insertion (Trial and Error to identify holes)
    # Holes are at +/- L/4 from the box center along the long axis.
    with step(r, 'cylinder_insertion') as s:
        box_axis = np.array(box.axis)
        box_center = np.array(box.center)
        p1 = box_center + (box.length / 4.0) * box_axis
        p2 = box_center - (box.length / 4.0) * box_axis
        
        box_floor = 0.004
        z_insert_start = box.top + 0.02
        
        # Pick cylinder for the first candidate hole
        dest_p1 = place_at(p1, z=box_floor, hover=z_insert_start)
        held, why = pick_for(r, cylinder, dest_p1)
        if held is None:
            return s.fail(why)
        
        # Try inserting into p1
        turn = held.plan.info['turn']
        tcp_p1, R_p1 = held.tcp_for(np.array([p1[0], p1[1], z_insert_start]), turn)
        r.move_line(tcp_p1, R_p1, T=1.0)
        
        seated, offset, worst, searches = r.insert(p1, z_insert_start, box_floor, T=2.0, R=R_p1, search_axis=box_axis)
        
        if seated:
            s.note(result='p1_is_round')
            cylinder_used_p1 = True
        else:
            s.note(result='p1_failed_trying_p2')
            # Lift and move to p2
            r.lift(0.05, R_p1, T=0.5)
            tcp_p2, R_p2 = held.tcp_for(np.array([p2[0], p2[1], z_insert_start]), turn)
            r.move_line(tcp_p2, R_p2, T=1.0)
            seated, offset, worst, searches = r.insert(p2, z_insert_start, box_floor, T=2.0, R=R_p2, search_axis=box_axis)
            
            if not seated:
                let_go(r, held)
                return s.fail('cylinder_stuck')
            cylinder_used_p1 = False
        
        let_go(r, held)

    # 3. Update Box Position (The box may have shifted)
    with step(r, 'update_box') as s:
        sc = see(r)
        # The box is the largest block remaining
        box = sc.find('block', exclude=()) 
        if box is None:
            return s.fail('perception')
        
        box_axis = np.array(box.axis)
        box_center = np.array(box.center)
        box_az = np.arctan2(box_axis[1], box_axis[0])
        
        # Identify which hole is for the cube based on cylinder's result
        p1_new = box_center + (box.length / 4.0) * box_axis
        p2_new = box_center - (box.length / 4.0) * box_axis
        
        cube_hole = p2_new if cylinder_used_p1 else p1_new
        z_insert_start = box.top + 0.02

    # 4. Cube Insertion
    with step(r, 'cube_insertion') as s:
        # The cube must be aligned with the box's long axis.
        # orient=('axis', box_az) ensures sides are parallel to box sides.
        dest_cube = place_at(cube_hole, z=box_floor, hover=z_insert_start, orient=('axis', box_az))
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        # Move to insertion start height
        turn = held.plan.info['turn']
        tcp_cube, R_cube = held.tcp_for(np.array([cube_hole[0], cube_hole[1], z_insert_start]), turn)
        r.move_line(tcp_cube, R_cube, T=1.0)
        
        # Perform compliant insertion with search along the box axis
        seated, offset, worst, searches = r.insert(
            cube_hole, 
            z_insert_start, 
            box_floor, 
            T=2.0, 
            R=R_cube, 
            search_axis=box_axis
        )
        
        if not seated:
            s.note(result='cube_not_seated')
            
        let_go(r, held)

    return None

