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
        
        # Big Box size
        w_bb = max(bb.length if bb.length else 0, bb.width if bb.width else 0)
        if w_bb == 0:
            w_bb = bb.radius * 2

        # Determine which wall is the back wall (BW) and which is the side wall (SW).
        # The back wall is roughly square to the arm's reach (radial vector).
        def get_inner_normal(wall, target):
            n = wall.normal if wall.normal is not None else np.array([1.0, 0.0])
            # Ensure normal points towards the box
            if np.dot(n, np.array(target) - np.array(wall.center)) < 0:
                n = -n
            return n

        # Use the first two walls identified.
        w0, w1 = walls[0], walls[1]
        n0 = get_inner_normal(w0, bb.center)
        n1 = get_inner_normal(w1, bb.center)
        
        rad0 = radial(w0.center)
        rad1 = radial(w1.center)
        
        # The back wall normal is most aligned with the radial vector from the base.
        if abs(np.dot(n0, rad0)) > abs(np.dot(n1, rad1)):
            bw, sw = w0, w1
            n_bw, n_sw = n0, n1
        else:
            bw, sw = w1, w0
            n_bw, n_sw = n1, n0

        # Corner point: Intersection of inner edges of the walls.
        # Wall thickness is 1cm. Inner edge is center + 0.005 * normal.
        p_bw_inner = np.array(bw.center) + 0.005 * n_bw
        p_sw_inner = np.array(sw.center) + 0.005 * n_sw
        
        v_bw = np.array(bw.axis) if bw.axis is not None else np.array([n_bw[1], -n_bw[0]])
        v_sw = np.array(sw.axis) if sw.axis is not None else np.array([n_sw[1], -n_sw[0]])
        
        # Solve: p_bw_inner + t*v_bw = p_sw_inner + s*v_sw
        rhs = p_sw_inner - p_bw_inner
        mat = np.array([v_bw, -v_sw]).T
        try:
            sol = np.linalg.solve(mat, rhs)
            p_corner = p_bw_inner + sol[0] * v_bw
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        # Target center when flush against both walls.
        c_target = p_corner + (w_bb / 2.0) * n_bw + (w_bb / 2.0) * n_sw

    # Use closed gripper as a pusher.
    r.open(0.0)
    push_z = 0.02 # Push mid-height of the box

    # Push strategy: 
    # 1. Push the box until it hits the back wall.
    # 2. Push the box until it hits the side wall.
    # We push in the direction of the normals to move the box towards the walls.
    # The pusher moves the box in direction n_bw, so the pusher itself must be at -n_bw.
    
    push_steps = [n_bw, n_sw]
    for i, dir_push in enumerate(push_steps):
        with step(r, f'push_{i}') as s_push:
            # Look again to get the current position of the big box.
            sc_curr = see(r)
            curr_candidates = get_candidates(sc_curr)
            if not curr_candidates:
                return s_push.fail('perception')
            bb_curr = sorted(curr_candidates, key=lambda p: p.radius, reverse=True)[0]
            
            # TCP start: on the face opposite the push direction.
            # TCP end: the target position for that face.
            tcp_start = np.array([bb_curr.center[0], bb_curr.center[1], push_z]) - dir_push * (w_bb / 2.0 + 0.03)
            tcp_end = np.array([c_target[0], c_target[1], push_z]) - dir_push * (w_bb / 2.0 + 0.03)
            
            # Rotation: align the gripper's push face with the push direction.
            az = np.arctan2(dir_push[1], dir_push[0])
            rot = topdown_R(az)
            
            try:
                r.move_line(tcp_start, rot, 1.0)
                r.move_line(tcp_end, rot, 3.0)
            except Exception:
                return s_push.fail('unreachable')
            r.home()

    # Stacking Phase: Put the small box on top of the big box.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_parts = get_candidates(sc_final)
        if len(final_parts) < 2:
            return s_stack.fail('perception')
        
        sorted_final = sorted(final_parts, key=lambda p: p.radius, reverse=True)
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
