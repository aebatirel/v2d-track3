from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    and put a small box on top of it.
    The big box is too wide to be picked up, so it must be pushed.
    """

    def get_candidates(sc):
        # Big box and walls may be 'board', 'tray', or 'block'.
        return sc.all('board') + sc.all('tray') + sc.all('block')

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

        # Determine which wall is the back wall (BW) and which is the side wall (SW).
        def get_inner_normal(wall, target_center):
            # Normal is a unit vector. Ensure it points from the wall towards the box.
            n = np.array(wall.normal) if wall.normal is not None else np.array([1.0, 0.0])
            if np.dot(n, np.array(target_center) - np.array(wall.center)) < 0:
                n = -n
            return n

        # Identify the back wall: its inner normal is most aligned with the radial vector from base.
        w0, w1 = walls[0], walls[1]
        n0_inner = get_inner_normal(w0, bb.center)
        n1_inner = get_inner_normal(w1, bb.center)
        
        rad0 = radial(w0.center)
        rad1 = radial(w1.center)
        
        if abs(np.dot(n0_inner, rad0)) > abs(np.dot(n1_inner, rad1)):
            bw, sw = w0, w1
            n_bw_inner, n_sw_inner = n0_inner, n1_inner
        else:
            bw, sw = w1, w0
            n_bw_inner, n_sw_inner = n1_inner, n0_inner

        # Corner point: Intersection of inner edges of the walls.
        # Wall thickness is 1cm. Inner edge is center + 0.005 * inner_normal.
        p_bw_inner = np.array(bw.center) + 0.005 * n_bw_inner
        p_sw_inner = np.array(sw.center) + 0.005 * n_sw_inner
        
        # Axis is the unit vector along the wall's long side.
        v_bw = np.array(bw.axis) if bw.axis is not None else np.array([n_bw_inner[1], -n_bw_inner[0]])
        v_sw = np.array(sw.axis) if sw.axis is not None else np.array([n_sw_inner[1], -n_sw_inner[0]])
        
        # Line intersection: p_bw_inner + t*v_bw = p_sw_inner + s*v_sw
        rhs = p_sw_inner - p_bw_inner
        mat = np.array([v_bw, -v_sw]).T
        try:
            sol = np.linalg.solve(mat, rhs)
            p_corner = p_bw_inner + sol[0] * v_bw
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Target center when flush against both walls.
        c_target = p_corner + (w_bb / 2.0) * n_bw_inner + (w_bb / 2.0) * n_sw_inner

    # Push the big box into the corner.
    # Gripper closed is used as the pusher.
    r.open(0.0)
    push_z = 0.02 

    # To push towards the wall, we push in the direction of the NEGATIVE inner normal.
    push_dirs = [-n_bw_inner, -n_sw_inner]
    
    for i, push_dir in enumerate(push_dirs):
        with step(r, f'push_{i}') as s_push:
            # Update current position of the big box for the next push.
            sc_curr = see(r)
            curr_candidates = get_candidates(sc_curr)
            if not curr_candidates:
                return s_push.fail('perception')
            bb_curr = sorted(curr_candidates, key=lambda p: p.radius, reverse=True)[0]
            c_curr = np.array(bb_curr.center)
            
            # TCP positions:
            # start is on the opposite side of the box from the push direction.
            # end is on the opposite side of the target center.
            # We use a slight offset (0.05) and an extra push (0.02) to ensure flushness.
            tcp_start = c_curr - push_dir * (w_bb / 2.0 + 0.1)
            tcp_end = c_target - push_dir * (w_bb / 2.0 + 0.05) - push_dir * 0.02
            
            # Orient gripper to face the push direction.
            az = np.arctan2(push_dir[1], push_dir[0])
            rot = topdown_R(az)
            
            try:
                # Move to start, then push.
                r.move_line(tcp_start, rot, 1.0)
                r.move_line(tcp_end, rot, 3.0)
            except Exception:
                return s_push.fail('unreachable')
            r.home()

    # Stacking Phase: Put the small box on top of the big box.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_candidates = get_candidates(sc_final)
        if len(final_candidates) < 2:
            return s_stack.fail('perception')
        
        # Big box is largest, small box is smallest.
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
