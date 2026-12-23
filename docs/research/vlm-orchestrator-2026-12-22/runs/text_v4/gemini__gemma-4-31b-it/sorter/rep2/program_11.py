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
    with step(r, 'initial_perception') as s:
        sc = see(r)
        parts = sc.all()
        if len(parts) < 3:
            return s.fail('perception')
        
        # The box is significantly larger than the pieces (length ~14cm vs ~3cm)
        box = max(parts, key=lambda p: p.length)
        others = [p for p in parts if p is not box]
        
        if len(others) < 2:
            return s.fail('perception')
        
        # Identify cylinder (roundest/larger radius) and cube
        cyl, cube = None, None
        best_fit = -1
        for p in others:
            res = outline_circle(p)
            if res and res.fit > best_fit:
                best_fit = res.fit
                cyl = p
        
        if cyl is None:
            # Fallback: larger of the two small pieces is usually the cylinder
            cyl = max(others, key=lambda p: p.radius)
            cube = [p for p in others if p is not cyl][0]
        else:
            cube = [p for p in others if p is not cyl][0]
        
        s.note(box_kind=box.kind, cyl_kind=cyl.kind, cube_kind=cube.kind)

    # 2. Cylinder Insertion
    cylinder_done = False
    used_hole_idx = -1
    
    with step(r, 'cylinder_insertion') as s:
        # Try both potential hole locations (+L/4 and -L/4 from center)
        for hole_idx in [0, 1]:
            # Re-perceive to account for any slight box shift
            sc_up = see(r)
            all_p = sc_up.all()
            if not all_p: return s.fail('perception')
            box_curr = max(all_p, key=lambda p: p.length)
            
            # Find the cylinder again (the rounder/larger of the remaining small parts)
            others_up = [p for p in all_p if p is not box_curr]
            cyl_curr = None
            if others_up:
                cyl_curr = max(others_up, key=lambda p: p.radius)
            
            if cyl_curr is None:
                return s.fail('perception')

            box_axis = np.array(box_curr.axis)
            box_center = np.array(box_curr.center)
            # Target the round hole; assume it's at one of the two ends
            target_hole = box_center + (box_curr.length / 4.0) * box_axis if hole_idx == 0 else box_center - (box_curr.length / 4.0) * box_axis
            
            # Insertion parameters
            z_start = box_curr.top + 0.02
            z_floor = 0.004
            h_fn = get_h_fn(z_start, z_floor)
            
            # High grasp to avoid colliding with the box lid during approach
            dest = place_at(target_hole, z=z_floor, hover=z_start)
            held, why = pick_for(r, cyl_curr, dest, at='high')
            if held is None:
                continue
            
            # Precise alignment above the hole
            tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_start]), held.plan.info['turn'])
            r.move_line(tcp_target, R_target, T=1.0)
            
            # Compliant insertion with search along the box axis to avoid tipping
            seated, offset, worst, searches = r.insert(
                target_hole, z_start, z_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
            )
            
            r.hold(0.5)
            let_go(r, held)
            
            # Verify if the piece is actually inside the box using the library helper
            sc_verify = see(r)
            box_v = max(sc_verify.all(), key=lambda p: p.length) if sc_verify.all() else None
            if box_v and check_in(r, 'block', place_at(box_v.center, z=0.0), within=0.1)['ok']:
                cylinder_done = True
                used_hole_idx = hole_idx
                break
        
        if not cylinder_done:
            return s.fail('cylinder_stuck')

    # 3. Cube Insertion
    with step(r, 'cube_insertion') as s:
        sc_up = see(r)
        all_p = sc_up.all()
        if not all_p: return s.fail('perception')
        box_curr = max(all_p, key=lambda p: p.length)
        
        # The remaining small piece is the cube
        others_up = [p for p in all_p if p is not box_curr]
        if not others_up:
            return s.fail('perception')
        cube_curr = others_up[0]

        box_axis = np.array(box_curr.axis)
        box_center = np.array(box_curr.center)
        box_az = np.arctan2(box_axis[1], box_axis[0])
        
        # Use the hole not used by the cylinder
        hole_idx = 1 if used_hole_idx == 0 else 0
        target_hole = box_center + (box_curr.length / 4.0) * box_axis if hole_idx == 0 else box_center - (box_curr.length / 4.0) * box_axis
        
        z_start = box_curr.top + 0.02
        z_floor = 0.004
        h_fn = get_h_fn(z_start, z_floor)
        
        # Cube MUST be aligned with the box's long axis to fit into the square hole
        dest_cube = place_at(target_hole, z=z_floor, hover=z_start, orient=('axis', box_az))
        held, why = pick_for(r, cube_curr, dest_cube, at='high')
        if held is None:
            return s.fail(why)
        
        # Align TCP above the square hole
        tcp_target, R_target = held.tcp_for(np.array([target_hole[0], target_hole[1], z_start]), held.plan.info['turn'])
        r.move_line(tcp_target, R_target, T=1.0)
        
        # Compliant insertion into the square hole
        seated_cube, offset_cube, worst_cube, searches_cube = r.insert(
            target_hole, z_start, z_floor, T=3.0, R=R_target, h_fn=h_fn, search_axis=box_axis
        )
        
        r.hold(0.5)
        let_go(r, held)

    return None
