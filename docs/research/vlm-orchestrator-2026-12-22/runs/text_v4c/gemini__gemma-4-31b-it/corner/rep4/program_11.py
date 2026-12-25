from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence,
    and put a small box (SB) on top of it.
    BB is too wide to be picked, so it must be pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Small box (SB) is the smallest.
        sb = min(all_parts, key=lambda p: p.radius)
        
        # Big box (BB) is the largest of the remaining.
        others = [p for p in all_parts if p is not sb]
        bb = max(others, key=lambda p: p.radius)
        
        # Fence consists of the rest.
        fence_parts = [p for p in others if p is not bb]
        if not fence_parts:
            return s.fail('perception')
        
        # Use fence points to find the L-corner.
        fence_pts = []
        for fp in fence_parts:
            fence_pts.extend(fp.P)
        fence_pts = np.array(fence_pts)[:, :2]
        
        xmin, ymin = np.min(fence_pts, axis=0)
        xmax, ymax = np.max(fence_pts, axis=0)
        
        # The inner corner (ix, iy) is where the BB will be flush.
        # The walls are 1cm thick.
        inner_corners = [
            (xmin + 0.01, ymin + 0.01),
            (xmin + 0.01, ymax - 0.01),
            (xmax - 0.01, ymin + 0.01),
            (xmax - 0.01, ymax - 0.01)
        ]
        
        w_bb = bb.radius * 2
        c_target = None
        
        # Find which inner corner and target center match the scene description:
        # Distance 20-22.5 cm from base, azimuth -28 to +8 degrees.
        for ix, iy in inner_corners:
            for sx in [1, -1]:
                for sy in [1, -1]:
                    tx, ty = ix + sx * (w_bb / 2), iy + sy * (w_bb / 2)
                    dist = np.sqrt(tx**2 + ty**2)
                    az = np.arctan2(ty, tx)
                    # Normalizing azimuth to (-pi, pi] is done by arctan2.
                    # Task range: -28 to +8 degrees.
                    if 0.20 <= dist <= 0.225 and np.radians(-28) <= az <= np.radians(8):
                        c_target = np.array([tx, ty])
                        # Store the target unit vectors for pushing.
                        u_back = np.array([sx, 0]) if abs(tx - ix) > abs(tx - (xmax if sx < 0 else xmin)) else np.array([0, sy])
                        # That's confusing. Let's just define the push axes from the corner.
                        u_x = np.array([sx, 0])
                        u_y = np.array([0, sy])
                        break
                if c_target is not None: break
            if c_target is not None: break
        
        if c_target is None:
            return s.fail('perception')

    # Pushing Phase.
    r.open(0.0) # Use closed gripper as a blunt pusher.
    push_z = 0.02 # Mid-height of BB.
    margin = 0.01
    
    # We push the box in two steps: first along X, then along Y (or vice versa).
    # Use the target center and initial center to determine push directions.
    c_init = np.array(bb.center)
    
    # Push axes: directions from the box center toward the target.
    dx = c_target[0] - c_init[0]
    dy = c_target[1] - c_init[1]
    
    # Push 1: X-axis
    if abs(dx) > 0.005:
        with step(r, 'push_x') as s_push:
            p_dir = np.array([1.0 if dx > 0 else -1.0, 0.0])
            # TCP start: opposite side of the box from the push direction.
            tcp_start = c_init - (w_bb / 2 + margin) * p_dir
            push_dist = dx * p_dir[0]
            tcp_end = tcp_start + push_dist * p_dir
            
            az = np.arctan2(p_dir[1], p_dir[0]) + np.pi/2
            rot = topdown_R(az)
            
            try:
                r.move_line(np.append(tcp_start, push_z), rot, 1.0)
                r.move_line(np.append(tcp_end, push_z), rot, 2.0)
            except Exception:
                return s_push.fail('unreachable')
            r.home()

    # Update position for second push
    with step(r, 'look_update') as s_up:
        sc_curr = see(r)
        bb_curr = max(sc_curr.all(), key=lambda p: p.radius)
        c_curr = np.array(bb_curr.center)

    # Push 2: Y-axis
    dy_curr = c_target[1] - c_curr[1]
    if abs(dy_curr) > 0.005:
        with step(r, 'push_y') as s_push:
            p_dir = np.array([0.0, 1.0 if dy_curr > 0 else -1.0])
            tcp_start = c_curr - (w_bb / 2 + margin) * p_dir
            push_dist = dy_curr * p_dir[1]
            tcp_end = tcp_start + push_dist * p_dir
            
            az = np.arctan2(p_dir[1], p_dir[0]) + np.pi/2
            rot = topdown_R(az)
            
            try:
                r.move_line(np.append(tcp_start, push_z), rot, 1.0)
                r.move_line(np.append(tcp_end, push_z), rot, 2.0)
            except Exception:
                return s_push.fail('unreachable')
            r.home()

    # Stacking Phase.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_parts = sc_final.all()
        if len(final_parts) < 2:
            return s_stack.fail('perception')
        
        # Identify boxes again.
        sb_final = min(final_parts, key=lambda p: p.radius)
        bb_final = max([p for p in final_parts if p is not sb_final], key=lambda p: p.radius)
        
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST
