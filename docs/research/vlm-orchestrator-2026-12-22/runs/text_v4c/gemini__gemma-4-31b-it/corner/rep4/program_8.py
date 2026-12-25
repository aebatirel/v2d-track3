from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    and put a small box on top of it.
    The big box is too wide to be picked up, so it must be pushed.
    """

    def get_candidates(sc):
        # The fence walls and boxes may be detected as boards or blocks.
        return sc.all('board') + sc.all('block') + sc.all('tray')

    with step(r, 'perception') as s:
        sc = see(r)
        candidates = get_candidates(sc)
        if len(candidates) < 3:
            return s.fail('perception')
        
        # Big Box is the largest, Small Box the smallest.
        sorted_parts = sorted(candidates, key=lambda p: p.radius, reverse=True)
        bb = sorted_parts[0]
        sb = sorted_parts[-1]
        
        # Walls are the remaining parts.
        walls = sorted_parts[1:-1]
        if len(walls) < 2:
            return s.fail('perception')
        
        # Big Box size (square box)
        w_bb = max(bb.length if bb.length else 0, bb.width if bb.width else 0)
        if w_bb == 0:
            w_bb = bb.radius * 2

        # Determine inner normals: point from wall towards the box.
        def get_inner_normal(wall, target_center):
            n = np.array(wall.normal) if wall.normal is not None else np.array([1.0, 0.0])
            if np.dot(n, np.array(target_center) - np.array(wall.center)) < 0:
                n = -n
            return n

        # Identify the back wall (BW): it's roughly square to the arm's reach.
        # Its normal is most aligned with the radial vector from the base.
        w0, w1 = walls[0], walls[1]
        n0 = get_inner_normal(w0, bb.center)
        n1 = get_inner_normal(w1, bb.center)
        rad_bb = radial(bb.center)
        
        if abs(np.dot(n0, rad_bb)) > abs(np.dot(n1, rad_bb)):
            bw, sw = w0, w1
            n_bw_inner, n_sw_inner = n0, n1
        else:
            bw, sw = w1, w0
            n_bw_inner, n_sw_inner = n1, n0

        # Corner point: Intersection of inner edges of the walls.
        # Wall thickness is 1 cm. Inner edge is center + 0.005 * inner_normal.
        p_bw_inner = np.array(bw.center) + 0.005 * n_bw_inner
        p_sw_inner = np.array(sw.center) + 0.005 * n_sw_inner
        
        v_bw = np.array(bw.axis) if bw.axis is not None else np.array([n_bw_inner[1], -n_bw_inner[0]])
        v_sw = np.array(sw.axis) if sw.axis is not None else np.array([n_sw_inner[1], -n_sw_inner[0]])
        
        # Intersection of p_bw + t*v_bw and p_sw + s*v_sw.
        rhs = p_sw_inner - p_bw_inner
        mat = np.array([v_bw, -v_sw]).T
        try:
            sol = np.linalg.solve(mat, rhs)
            p_corner = p_bw_inner + sol[0] * v_bw
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Target center when flush against both walls.
        c_target = p_corner + (w_bb / 2.0) * n_bw_inner + (w_bb / 2.0) * n_sw_inner

    # Pushing Phase: Use the closed gripper as a pusher.
    r.open(0.0) 
    push_z = 0.02  # Height of pusher (mid-height of big box)

    # Push sequence: 1. Towards BW, 2. Towards SW, 3. Towards BW again.
    push_targets = [
        (n_bw_inner, 'back_wall'),
        (n_sw_inner, 'side_wall'),
        (n_bw_inner, 'final_flush')
    ]
    
    for n_inner, name in push_targets:
        with step(r, f'push_{name}') as s_push:
            # Current box center for starting the push.
            sc_curr = see(r)
            curr_candidates = get_candidates(sc_curr)
            if not curr_candidates:
                return s_push.fail('perception')
            bb_curr = sorted(curr_candidates, key=lambda p: p.radius, reverse=True)[0]
            c_curr = np.array(bb_curr.center)
            
            # Push direction is opposite to the inner normal.
            push_dir = -n_inner
            
            # TCP start: offset from center, away from the wall.
            # TCP end: target position, pushing slightly past the target to ensure flushness.
            tcp_start = c_curr + (w_bb / 2.0 + 0.02) * n_inner
            tcp_end = c_target + (w_bb / 2.0 + 0.02) * n_inner - 0.04 * n_inner
            
            # Orient gripper to face the push direction.
            az = np.arctan2(push_dir[1], push_dir[0])
            rot = topdown_R(az)
            
            # Set TCP Z to push_z.
            p_start = np.append(tcp_start, push_z)
            p_end = np.append(tcp_end, push_z)
            
            try:
                r.move_line(p_start, rot, 1.0)
                r.move_line(p_end, rot, 3.0)
            except Exception:
                return s_push.fail('unreachable')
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
        
        # Place small box on top of the big box.
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST

