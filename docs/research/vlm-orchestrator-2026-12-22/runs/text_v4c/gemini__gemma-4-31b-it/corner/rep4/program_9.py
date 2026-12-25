from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence,
    and put a small box on top of it.
    The big box is too wide to be picked up, so it must be pushed.
    """

    def get_parts(sc):
        # Fence walls and boxes can be 'board' or 'block'.
        return sc.all('board') + sc.all('block') + sc.all('tray')

    with step(r, 'perception') as s:
        sc = see(r)
        candidates = get_parts(sc)
        if len(candidates) < 3:
            return s.fail('perception')
        
        # The big box is the largest, the small box the smallest.
        sorted_parts = sorted(candidates, key=lambda p: p.radius, reverse=True)
        bb = sorted_parts[0]
        sb = sorted_parts[-1]
        walls = sorted_parts[1:-1]
        
        if len(walls) < 2:
            return s.fail('perception')
        
        # Big box size
        w_bb = max(bb.length if bb.length else 0, bb.width if bb.width else 0)
        if w_bb == 0:
            w_bb = bb.radius * 2

        # Helper to get the inner normal (pointing from wall towards the big box).
        def get_inner_normal(wall, target_center):
            if wall.kind == 'board' and wall.normal is not None:
                n = np.array(wall.normal)
            else:
                # Fallback to vector from wall center to box center.
                n = np.array(target_center) - np.array(wall.center)
                n = n / np.linalg.norm(n)
            
            if np.dot(n, np.array(target_center) - np.array(wall.center)) < 0:
                n = -n
            return n

        # Identify the back wall (BW) and side wall (SW).
        # Back wall normal is roughly aligned with the radial vector from the base.
        w0, w1 = walls[0], walls[1]
        n0 = get_inner_normal(w0, bb.center)
        n1 = get_inner_normal(w1, bb.center)
        
        # The box's center is roughly 20-25 cm from the base.
        rad_bb = np.array(bb.center) / np.linalg.norm(bb.center)
        
        if abs(np.dot(n0, rad_bb)) > abs(np.dot(n1, rad_bb)):
            bw, sw = w0, w1
            n_bw_inner, n_sw_inner = n0, n1
        else:
            bw, sw = w1, w0
            n_bw_inner, n_sw_inner = n1, n0

        # Corner point: Intersection of inner edges of the walls.
        # Walls are 1cm thick. Inner edge is center + 0.005 * inner_normal.
        p_bw_inner = np.array(bw.center) + 0.005 * n_bw_inner
        p_sw_inner = np.array(sw.center) + 0.005 * n_sw_inner
        
        # Wall axes.
        v_bw = np.array(bw.axis) if bw.axis is not None else np.array([n_bw_inner[1], -n_bw_inner[0]])
        v_sw = np.array(sw.axis) if sw.axis is not None else np.array([n_sw_inner[1], -n_sw_inner[0]])
        
        # Intersection of lines: p_bw_inner + t*v_bw = p_sw_inner + s*v_sw
        rhs = p_sw_inner - p_bw_inner
        mat = np.array([v_bw, -v_sw]).T
        try:
            sol = np.linalg.solve(mat, rhs)
            p_corner = p_bw_inner + sol[0] * v_bw
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Target center when BB is flush in the corner.
        c_target = p_corner + (w_bb / 2.0) * n_bw_inner + (w_bb / 2.0) * n_sw_inner

    # Pushing Phase.
    r.open(0.0) # Close gripper to use it as a pusher.
    push_z = 0.02 # Mid-height of the big box.
    margin = 0.01 # Gap between TCP and box surface.
    
    # We push the box in two steps: first against the back wall, then against the side wall.
    push_configs = [
        (n_bw_inner, 'back_wall'),
        (n_sw_inner, 'side_wall')
    ]
    
    for n_inner, name in push_configs:
        with step(r, f'push_{name}') as s_push:
            sc_curr = see(r)
            curr_candidates = get_parts(sc_curr)
            if not curr_candidates:
                return s_push.fail('perception')
            bb_curr = max(curr_candidates, key=lambda p: p.radius)
            c_curr = np.array(bb_curr.center)
            
            # Direction of the push is opposite to the inner normal.
            push_dir = -n_inner
            
            # TCP distance from center: radius + margin.
            dist_tcp = (w_bb / 2.0) + margin
            
            # TCP Start: offset from current center along the normal.
            tcp_start = c_curr + dist_tcp * n_inner
            
            # TCP End: move BB until its projection on the normal matches the target.
            # Distance to push: (C_curr - C_target) dot n_inner.
            push_dist = np.dot(c_curr - c_target, n_inner)
            tcp_end = tcp_start - push_dist * n_inner
            
            # Gripper orientation: pads parallel to the push direction.
            # Azimuth of the gripper opening is perpendicular to the push direction.
            az = np.arctan2(push_dir[1], push_dir[0]) + np.pi/2
            rot = topdown_R(az)
            
            p_start = np.append(tcp_start, push_z)
            p_end = np.append(tcp_end, push_z)
            
            try:
                r.move_line(p_start, rot, 1.0)
                r.move_line(p_end, rot, 2.0)
            except Exception:
                return s_push.fail('unreachable')
            r.home()

    # Stacking Phase: Put small box on top of big box.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_candidates = get_parts(sc_final)
        if len(final_candidates) < 2:
            return s_stack.fail('perception')
        
        sorted_final = sorted(final_candidates, key=lambda p: p.radius, reverse=True)
        bb_final = sorted_final[0]
        sb_final = sorted_final[-1]
        
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

