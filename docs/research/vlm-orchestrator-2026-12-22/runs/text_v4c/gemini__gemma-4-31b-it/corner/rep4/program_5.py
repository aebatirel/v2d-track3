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
        # Small box is likely 'block'.
        return sc.all('board') + sc.all('tray') + sc.all('block')

    with step(r, 'perception') as s:
        sc = see(r)
        candidates = get_candidates(sc)
        if len(candidates) < 4:
            return s.fail('perception')
        
        # Big Box is the largest, Small Box the smallest.
        # Walls are in between.
        sorted_parts = sorted(candidates, key=lambda p: p.radius, reverse=True)
        bb = sorted_parts[0]
        sb = sorted_parts[-1]
        walls = sorted_parts[1:3]
        if len(walls) < 2:
            return s.fail('perception')
            
        # The big box is square. Width is the larger dimension.
        w_bb = max(bb.length if bb.length else 0, bb.width if bb.width else 0)
        if w_bb == 0: w_bb = bb.radius * 2

        # Identify the inner normals (pointing from wall into the corner's open space).
        # Inner normal points towards the big box.
        def get_inner_normal(wall, target):
            if wall.normal is not None:
                n = wall.normal
            else:
                # Estimate axis from points P if normal is missing
                pts = np.array(wall.P)[:, :2]
                if len(pts) < 2: return np.array([1.0, 0.0])
                centered = pts - np.mean(pts, axis=0)
                cov = np.cov(centered.T)
                vals, vecs = np.linalg.eigh(cov)
                axis = vecs[:, 1]
                n = np.array([-axis[1], axis[0]])
            
            # Normal that points towards the target (big box)
            if np.dot(n, target - wall.center) < 0:
                n = -n
            return n

        n_bw_raw = get_inner_normal(walls[0], bb.center)
        n_sw_raw = get_inner_normal(walls[1], bb.center)
        
        # The back wall is roughly square to the arm's reach (radial vector).
        # So its normal is roughly aligned with the radial vector.
        rad = radial(walls[0].center)
        if abs(np.dot(n_bw_raw, rad)) < abs(np.dot(n_sw_raw, rad)):
            # walls[1] is likely the back wall
            n_bw = get_inner_normal(walls[1], bb.center)
            n_sw = get_inner_normal(walls[0], bb.center)
            bw, sw = walls[1], walls[0]
        else:
            n_bw = n_bw_raw
            n_sw = n_sw_raw
            bw, sw = walls[0], walls[1]

        # Corner point: Intersection of inner edges of the walls.
        # Inner edge = center + (thickness/2)*normal. 
        # Thickness is 1cm = 0.01m.
        p_bw_inner = bw.center + 0.005 * n_bw
        p_sw_inner = sw.center + 0.005 * n_sw
        
        v_bw = bw.axis if bw.axis is not None else np.array([n_bw[1], -n_bw[0]])
        v_sw = sw.axis if sw.axis is not None else np.array([n_sw[1], -n_sw[0]])
        
        # Intersection: p_bw_inner + t*v_bw = p_sw_inner + s*v_sw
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
    push_z = 0.02 # Mid-height of big box

    # Push strategy: 
    # 1. Push against the back wall to align.
    # 2. Push against the side wall to slide into the corner.
    # Push directions (the direction the box moves).
    push_dirs = [-n_bw, -n_sw]
    
    for i, d in enumerate(push_dirs):
        with step(r, f'push_{i}') as s_push:
            # Get current big box position.
            sc_up = see(r)
            all_p = get_candidates(sc_up)
            if not all_p: return s_push.fail('perception')
            bb_curr = sorted(all_p, key=lambda p: p.radius, reverse=True)[0]
            
            # TCP start: on the face opposite the push direction.
            # Face is at center - d * (w_bb/2).
            # We place the TCP slightly further back (e.g., 2cm) to ensure a good push.
            tcp_start = np.array([bb_curr.center[0], bb_curr.center[1], push_z]) - d * (w_bb / 2.0 + 0.02)
            # TCP end: the target position for the face.
            tcp_end = np.array([c_target[0], c_target[1], push_z]) - d * (w_bb / 2.0 + 0.02)
            
            rot = topdown_R(np.arctan2(d[1], d[0]))
            r.move_line(tcp_start, rot, 1.0)
            r.move_line(tcp_end, rot, 3.0)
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
