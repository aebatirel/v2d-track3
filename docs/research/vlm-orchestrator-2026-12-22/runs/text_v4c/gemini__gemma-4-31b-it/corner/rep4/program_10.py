from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence,
    and put a small box (SB) on top of it.
    The big box is too wide to be picked up, so it must be pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The small box is the smallest.
        sb = min(all_parts, key=lambda p: p.radius)
        
        # The big box is the squarest of the remaining large parts.
        others = [p for p in all_parts if p != sb]
        bb = min(others, key=lambda p: abs((p.length if p.length else p.radius*2) - (p.width if p.width else p.radius*2)))
        
        # The fence consists of the rest.
        fence_parts = [p for p in others if p != bb]
        if not fence_parts:
            return s.fail('perception')
        
        # Combine points of all fence components to find the L-corner.
        fence_pts = []
        for fp in fence_parts:
            fence_pts.extend(fp.P)
        fence_pts = np.array(fence_pts)[:, :2]
        
        min_x, min_y = np.min(fence_pts, axis=0)
        max_x, max_y = np.max(fence_pts, axis=0)
        
        # The outer corner of the L-shape is the corner of the bounding box
        # that has the highest density of fence points.
        bbox_corners = [
            (min_x, min_y), (min_x, max_y), (max_x, min_y), (max_x, max_y)
        ]
        
        best_corner = None
        max_count = -1
        for c in bbox_corners:
            count = np.sum(np.linalg.norm(fence_pts - np.array(c), axis=1) < 0.02)
            if count > max_count:
                max_count = count
                best_corner = c
        
        ox, oy = best_corner
        # Wall directions from outer corner (pointing into the L).
        vx = np.array([1.0, 0.0]) if ox == min_x else np.array([-1.0, 0.0])
        vy = np.array([0.0, 1.0]) if oy == min_y else np.array([0.0, -1.0])
        
        # Inner corner: offset by wall thickness (approx 1 cm).
        ix, iy = ox + 0.01 * vx[0], oy + 0.01 * vy[0] # This is slightly wrong in logic, see below.
        # Correct Inner Corner is (ox + 0.01*vx, oy + 0.01*vy)
        p_inner = np.array([ox, oy]) + 0.01 * (vx + vy)
        
        # Target center when BB is flush in the corner.
        w_bb = bb.radius * 2
        c_target = p_inner + (w_bb / 2.0) * (vx + vy)

    # Pushing Phase.
    # Close gripper to use it as a blunt pusher.
    r.open(0.0) 
    push_z = 0.02 # Approximately mid-height of BB.
    margin = 0.01 # Gap between TCP and box surface for approach.
    
    # We push the box in two perpendicular steps.
    # Directions to push are opposite to the wall normals (towards the inner corner).
    push_dirs = [-vx, -vy]
    
    for p_dir in push_dirs:
        with step(r, 'push_step') as s_push:
            sc_curr = see(r)
            # Find BB again to update position.
            curr_parts = sc_curr.all()
            if not curr_parts: return s_push.fail('perception')
            # BB is the largest part remaining (since SB is small).
            bb_curr = max(curr_parts, key=lambda p: p.radius)
            c_curr = np.array(bb_curr.center)
            
            # We push along p_dir. The pusher (TCP) must be placed at 
            # c_curr - (w/2 + margin) * p_dir.
            # Because p_dir is already the push direction (e.g. -vx), 
            # we offset along -p_dir (which is vx).
            offset_vec = (w_bb / 2.0 + margin) * (-p_dir)
            tcp_start = c_curr + offset_vec
            
            # Goal: move BB center to target center along this axis.
            # Distance to push is the projection of (c_curr - c_target) onto p_dir.
            push_dist = np.dot(c_curr - c_target, p_dir)
            if push_dist < 0.005: # Already close enough.
                continue
                
            tcp_end = tcp_start + push_dist * p_dir
            
            # Gripper azimuth perpendicular to push direction.
            az = np.arctan2(p_dir[1], p_dir[0]) + np.pi/2
            rot = topdown_R(az)
            
            p_start = np.append(tcp_start, push_z)
            p_end = np.append(tcp_end, push_z)
            
            try:
                r.move_line(p_start, rot, 1.0)
                r.move_line(p_end, rot, 2.0)
            except Exception:
                return s_push.fail('unreachable')
            r.home()

    # Stacking Phase.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_parts = sc_final.all()
        if len(final_parts) < 2:
            return s_stack.fail('perception')
        
        # BB is the largest, SB is the smallest.
        sorted_f = sorted(final_parts, key=lambda p: p.radius, reverse=True)
        bb_final = sorted_f[0]
        sb_final = sorted_f[-1]
        
        # Target is on top of the now-cornered BB.
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None
