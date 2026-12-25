from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    and put a small box on top of it.
    
    The big box is too wide to be picked up, so it must be pushed.
    """

    def get_candidates(sc):
        # The big box and walls are likely seen as 'tray' or 'board' due to their dimensions.
        # The small box is likely a 'block'.
        return sc.all('tray') + sc.all('board') + sc.all('block')

    with step(r, 'perception') as s:
        sc = see(r)
        candidates = get_candidates(sc)
        if len(candidates) < 4:
            return s.fail('perception')
        
        # Sort by radius/size: Big Box (largest), Walls (middle), Small Box (smallest).
        sorted_parts = sorted(candidates, key=lambda p: p.radius, reverse=True)
        bb = sorted_parts[0]
        sb = sorted_parts[-1]
        # The two walls should be the next largest.
        walls = sorted_parts[1:3]
        if len(walls) < 2:
            return s.fail('perception')
            
        # Identify Back Wall (bw) and Side Wall (sw).
        # Back wall's axis is roughly perpendicular to the radial vector from the base.
        wall_rad_dots = []
        for w in walls:
            rad = radial(w.center)
            axis = w.axis if w.axis is not None else np.array([1.0, 0.0])
            wall_rad_dots.append((w, abs(np.dot(axis, rad))))
        
        wall_rad_dots.sort(key=lambda x: x[1])
        bw = wall_rad_dots[0][0]
        sw = wall_rad_dots[1][0]
        
        # Determine inner normals (pointing from wall towards the interior of the corner).
        # Back wall faces the base; normal pointing into the corner points AWAY from the base.
        n_b = bw.normal if np.dot(bw.normal, radial(bw.center)) > 0 else -bw.normal
        # Side wall normal should point towards the big box's initial position.
        n_s = sw.normal if np.dot(sw.normal, bb.center - sw.center) > 0 else -sw.normal
        
        # Corner point: intersection of inner edges.
        # Inner edge of bw: p1 + t*v1; Inner edge of sw: p2 + s*v2.
        p1 = bw.center + n_b * 0.005 # 1cm thick wall
        v1 = bw.axis if bw.axis is not None else np.array([1.0, 0.0])
        p2 = sw.center + n_s * 0.005
        v2 = sw.axis if sw.axis is not None else np.array([1.0, 0.0])
        
        # Solve p1 + t*v1 = p2 + s*v2 => t*v1 - s*v2 = p2 - p1
        rhs = p2 - p1
        mat = np.array([v1, -v2]).T
        try:
            sol = np.linalg.solve(mat, rhs)
            p_corner = p1 + sol[0] * v1
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Big box dimensions.
        w_bb = bb.width if bb.width > 0 else bb.length
        # Target center when flush against both walls.
        c_target = p_corner + (w_bb / 2.0) * n_b + (w_bb / 2.0) * n_s

    # Close gripper to use it as a pusher.
    r.open(0.0)
    push_z = 0.02 # Mid-height of big box (3.0-3.8 cm)

    # Sequence of pushes to align and seat the box in the corner.
    # 1. Push towards back wall.
    # 2. Push towards side wall.
    # 3. Push towards back wall again for final flushness.
    push_dirs = [-n_b, -n_s, -n_b]
    
    for i, d in enumerate(push_dirs):
        with step(r, f'push_{i}') as s_push:
            # Update BB position before each push.
            sc_update = see(r)
            current_candidates = get_candidates(sc_update)
            if not current_candidates: return s_push.fail('perception')
            bb_curr = sorted(current_candidates, key=lambda p: p.radius, reverse=True)[0]
            
            # Position TCP on the face opposite to the push direction.
            # TCP start: slightly behind the box's current center along the push direction.
            tcp_start = np.array([bb_curr.center[0], bb_curr.center[1], push_z]) - d * (w_bb / 2.0 + 0.02)
            # TCP end: slightly behind the target center.
            tcp_end = np.array([c_target[0], c_target[1], push_z]) - d * (w_bb / 2.0 + 0.005)
            
            rot = topdown_R(np.arctan2(d[1], d[0]))
            r.move_line(tcp_start, rot, 1.0)
            r.move_line(tcp_end, rot, 3.0)
            r.home()

    # Stacking Phase: Place the small box on top of the big box.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_candidates = get_candidates(sc_final)
        if len(final_candidates) < 2:
            return s_stack.fail('perception')
        
        sorted_final = sorted(final_candidates, key=lambda p: p.radius, reverse=True)
        bb_final = sorted_final[0]
        sb_final = sorted_final[-1]
        
        # Use place_on to target the top center of the big box.
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST
