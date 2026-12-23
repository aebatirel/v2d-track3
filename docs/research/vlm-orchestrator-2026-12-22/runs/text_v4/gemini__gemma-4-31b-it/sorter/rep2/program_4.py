from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole for the cylinder and a square hole for the cube.
    The holes are centered in each half of the box's lid along its long axis.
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
        # Using max of length/width as they are both 'block' kinds
        p_a, p_b = others[0], others[1]
        size_a = max(p_a.length, p_a.width)
        size_b = max(p_b.length, p_b.width)
        if size_a > size_b:
            cylinder, cube = p_a, p_b
        else:
            cylinder, cube = p_b, p_a
        
        s.note(box_kind=box.kind, cyl_kind=cylinder.kind, cube_kind=cube.kind)

    # Setup hole candidates
    # Holes are centered in each half of the box's lid along its long axis.
    box_axis = np.array(box.axis)
    box_center = np.array(box.center)
    # Holes are roughly at +/- L/4 from center along the long axis
    p1 = box_center + (box.length / 4.0) * box_axis
    p2 = box_center - (box.length / 4.0) * box_axis
    
    # Constants from task
    box_floor = 0.004
    z_insert_start = 0.06
    box_az = np.arctan2(box_axis[1], box_axis[0])

    # 2. Insert Cylinder
    # We try p1. If it's not seated, it's the square hole, so we try p2.
    with step(r, 'cylinder_insertion') as s:
        # Target for pick_for (generic place_at)
        dest_p1 = place_at(p1, z=box_floor)
        held, why = pick_for(r, cylinder, dest_p1)
        if held is None:
            return s.fail(why)
        
        # Move to insertion start
        R_cyl = held.tcp_for(p1, held.plan.info['turn'])
        r.move_line([p1[0], p1[1], z_insert_start], R_cyl, T=1.0)
        
        # Try p1
        seated, offset, worst, searches = r.insert(p1, z_insert_start, box_floor, T=2.0, R=R_cyl, h_fn=None, search_axis=None)
        
        if not seated:
            s.note(result='p1_failed_trying_p2')
            # It's the square hole; the round hole is p2.
            # Lift up first
            r.lift(0.05, R_cyl, T=0.5)
            # Move to p2
            R_cyl_p2 = held.tcp_for(p2, held.plan.info['turn'])
            r.move_line([p2[0], p2[1], z_insert_start], R_cyl_p2, T=1.0)
            seated, offset, worst, searches = r.insert(p2, z_insert_start, box_floor, T=2.0, R=R_cyl_p2, h_fn=None, search_axis=None)
            
            if not seated:
                # This should not happen if perception is correct
                let_go(r, held)
                return s.fail('cylinder_stuck')
            
            cylinder_hole = p2
            cube_hole = p1
        else:
            cylinder_hole = p1
            cube_hole = p2
        
        let_go(r, held)

    # 3. Update Box Position (The box may have shifted during cylinder insertion)
    with step(r, 'update_box') as s:
        sc = see(r)
        box = sc.find('block', exclude=()) # find the largest block (box)
        if box is None:
            return s.fail('perception')
        
        # Recalculate holes based on new box pose
        box_axis = np.array(box.axis)
        box_center = np.array(box.center)
        # We already identified which side is which, so we just update coordinates
        # We need to map our previously found hole indices back to the new coords
        # If cylinder_hole was p1 (relative to old box), it's now the same relative pos.
        # Let's just use the original logic: we know if the 'positive' or 'negative' side is round.
        is_p1_round = (np.array(cylinder_hole) - np.array(box_center)).dot(box_axis) > 0
        
        p1_new = box_center + (box.length / 4.0) * box_axis
        p2_new = box_center - (box.length / 4.0) * box_axis
        
        if is_p1_round:
            cyl_hole_final = p1_new
            cube_hole_final = p2_new
        else:
            cyl_hole_final = p2_new
            cube_hole_final = p1_new
        
        box_az = np.arctan2(box_axis[1], box_axis[0])

    # 4. Insert Cube
    # The cube must be aligned with the box axes.
    with step(r, 'cube_insertion') as s:
        # orient=('axis', box_az) makes the cube's sides parallel to the box's sides
        dest_cube = place_at(cube_hole_final, z=box_floor, orient=('axis', box_az))
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)
        
        # Move to insertion start
        R_cube = held.tcp_for(cube_hole_final, held.plan.info['turn'])
        r.move_line([cube_hole_final[0], cube_hole_final[1], z_insert_start], R_cube, T=1.0)
        
        # Use r.insert with search_axis along the box axis to find the square hole
        seated, offset, worst, searches = r.insert(
            cube_hole_final, 
            z_insert_start, 
            box_floor, 
            T=2.0, 
            R=R_cube, 
            h_fn=None, 
            search_axis=box_axis
        )
        
        if not seated:
            s.note(result='cube_not_seated')
            # Try a small shift if not seated? No, r.insert search_axis already does that.
            
        let_go(r, held)

    return None

