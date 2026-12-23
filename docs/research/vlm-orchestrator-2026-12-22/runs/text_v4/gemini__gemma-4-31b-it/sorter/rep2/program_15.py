from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put a cube and a cylinder into a toy shape-sorter box.
    The box has a round hole (for the cylinder) and a square hole (for the cube).
    
    Strategy:
    1. Identify the box, cylinder, and cube using perception.
    2. The cylinder only fits in the round hole; the cube only in the square hole.
    3. We try inserting the cylinder into one of the two holes. If it doesn't fit 
       (not seated) or is unreachable, we try the other.
    4. Once the cylinder is inserted, we put the cube into the remaining hole,
       ensuring it is aligned with the box axis.
    5. Use 'at=rim' grasps and r.insert for compliant insertion to avoid 'stuck' and 'unreachable'.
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
        
        # Identify cylinder as the roundest part using outline_circle
        cyl, cube = None, None
        best_fit = -1
        for p in others:
            res = outline_circle(p)
            if res and res.fit > best_fit:
                best_fit = res.fit
                cyl = p
        
        if cyl is None:
            # Fallback: assume the one with the larger radius is the cylinder
            cyl = max(others, key=lambda p: p.radius)
            cube = [p for p in others if p is not cyl][0]
        else:
            cube = [p for p in others if p is not cyl][0]
            
        s.note(box_id=id(box), cyl_id=id(cyl), cube_id=id(cube))

    # Setup hole targets
    box_axis = np.array(box.axis)
    box_center = np.array(box.center)
    # Holes are roughly length/4 from the center along the long axis
    hole0_xy = box_center + (box.length / 4.0) * box_axis
    hole1_xy = box_center - (box.length / 4.0) * box_axis
    holes = [hole0_xy, hole1_xy]

    # 2. Cylinder Insertion
    cylinder_done = False
    used_hole_idx = -1
    
    for idx in range(2):
        with step(r, f'cylinder_try_{idx}') as s:
            target_hole = holes[idx]
            z_start = box.top + 0.01
            z_floor = 0.004
            
            # Use a high grasp (at='rim') for better reachability during insertion
            dest = place_at(target_hole, z=z_start, hover=z_start + 0.04)
            held, why = pick_for(r, cyl, dest, at='rim')
            
            if held is None:
                if why == 'unreachable':
                    s.note(msg=f"Hole {idx} unreachable, trying next")
                    continue
                return s.fail(why)
            
            # Move to start position
            tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_start]), held.plan.info['turn'])
            r.move_line(tcp_target, R_target, T=1.0)
            
            # Compliant insertion
            h_fn = get_h_fn(z_start, z_floor)
            seated, offset, worst, searches = r.insert(
                target_hole, z_start, z_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
            )
            
            if seated:
                r.hold(0.2)
                let_go(r, held)
                cylinder_done = True
                used_hole_idx = idx
                break
            else:
                # Not seated: either wrong hole or just missed. Try to put it back and try next hole.
                s.note(msg="Not seated, trying other hole")
                # Move back up before letting go to avoid knocking box
                r.lift(0.04, R_target, T=1.0)
                let_go(r, held)
                r.home()

    if not cylinder_done:
        return 'cylinder_stuck'

    # 3. Cube Insertion
    with step(r, 'cube_insertion') as s:
        # Target the hole not used by the cylinder
        hole_idx = 1 if used_hole_idx == 0 else 0
        target_hole = holes[hole_idx]
        
        box_az = np.arctan2(box_axis[1], box_axis[0])
        z_start = box.top + 0.01
        z_floor = 0.004
        
        # Cube MUST be aligned with the box's long axis to fit the square hole
        dest_cube = place_at(target_hole, z=z_start, hover=z_start + 0.04, orient=('axis', box_az))
        held, why = pick_for(r, cube, dest_cube, at='rim')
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
        
        r.hold(0.2)
        let_go(r, held)

    return None

