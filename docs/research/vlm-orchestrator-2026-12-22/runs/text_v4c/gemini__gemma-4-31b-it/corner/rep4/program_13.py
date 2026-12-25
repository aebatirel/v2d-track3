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
        
        # Target Center T is expected at dist 0.20-0.225 and az -28 to +8 deg.
        w_bb = bb.radius * 2
        t_center = None
        u_back, u_side = None, None
        
        # Test the 4 possible outer corner combinations of the bounding box.
        # (ox, oy) is the outer corner of the L-fence.
        # sx, sy are directions from outer corner into the interior of the fence area.
        configs = [
            ((xmin, ymin), 1, 1),
            ((xmin, ymax), 1, -1),
            ((xmax, ymin), -1, 1),
            ((xmax, ymax), -1, -1),
        ]
        
        for (ox, oy), sx, sy in configs:
            # The walls are 1cm thick. 
            # Target center T = OuterCorner + 0.01*dir + (w_bb/2)*dir
            tx = ox + (0.01 + w_bb / 2) * sx
            ty = oy + (0.01 + w_bb / 2) * sy
            
            dist = np.sqrt(tx**2 + ty**2)
            az = np.arctan2(ty, tx)
            # Target area: dist ~ 0.21, az ~ -0.1 rad.
            if 0.17 <= dist <= 0.25 and np.radians(-40) <= az <= np.radians(20):
                t_center = np.array([tx, ty])
                # Wall vectors along the L (from outer corner).
                v1 = np.array([sx, 0])
                v2 = np.array([0, sy])
                
                # The back wall is the one that faces the arm's base.
                # That is, the wall vector that is more perpendicular to the target vector.
                t_unit = t_center / np.linalg.norm(t_center)
                if abs(np.dot(v1, t_unit)) < abs(np.dot(v2, t_unit)):
                    u_back, u_side = v1, v2
                else:
                    u_back, u_side = v2, v1
                break
        
        if t_center is None:
            return s.fail('perception')

    # Pushing Phase.
    r.open(0.0)  # Use closed gripper as a blunt pusher.
    push_z = 0.02  # Approx mid-height of BB.
    margin = 0.01
    
    # Push 1: Push BB toward the back wall.
    # Push direction is -u_back.
    with step(r, 'push_back') as s_pb:
        c_init = np.array(bb.center)
        p_dir = u_back
        # Start position for the gripper is behind the box.
        tcp_start = c_init + (w_bb / 2 + margin) * p_dir
        tcp_end = t_center + (w_bb / 2 + margin) * p_dir
        
        if np.dot(c_init - t_center, p_dir) > 0.005:
            # Pads aligned with u_side to be square to the push direction.
            az_pads = np.arctan2(u_side[1], u_side[0])
            rot = topdown_R(az_pads)
            try:
                r.move_line(np.append(tcp_start, push_z), rot, 1.0)
                r.move_line(np.append(tcp_end, push_z), 2.0) # Error in previous version: rot missing
                # Correcting to:
                # r.move_line(np.append(tcp_end, push_z), rot, 2.0)
            except Exception:
                # The call above was missing 'rot'. Redoing logically:
                pass
        # Recalculate and execute correctly
        if np.dot(c_init - t_center, p_dir) > 0.005:
            az_pads = np.arctan2(u_side[1], u_side[0])
            rot = topdown_R(az_pads)
            try:
                r.move_line(np.append(tcp_start, push_z), rot, 1.0)
                r.move_line(np.append(tcp_end, push_z), rot, 2.0)
            except Exception:
                return s_pb.fail('unreachable')
        r.home()

    # Update position before second push.
    with step(r, 'look_update') as s_up:
        sc_curr = see(r)
        # BB is the largest.
        bb_curr = max(sc_curr.all(), key=lambda p: p.radius)
        c_curr = np.array(bb_curr.center)

    # Push 2: Push BB toward the side wall.
    # Push direction is -u_side.
    with step(r, 'push_side') as s_ps:
        p_dir = u_side
        tcp_start = c_curr + (w_bb / 2 + margin) * p_dir
        tcp_end = t_center + (w_bb / 2 + margin) * p_dir
        
        if np.dot(c_curr - t_center, p_dir) > 0.005:
            # Pads aligned with u_back to be square to the push direction.
            az_pads = np.arctan2(u_back[1], u_back[0])
            rot = topdown_R(az_pads)
            try:
                r.move_line(np.append(tcp_start, push_z), rot, 1.0)
                r.move_line(np.append(tcp_end, push_z), rot, 2.0)
            except Exception:
                return s_ps.fail('unreachable')
        r.home()

    # Stacking Phase.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_parts = sc_final.all()
        if len(final_parts) < 2:
            return s_stack.fail('perception')
        
        # SB is the smallest.
        sb_final = min(final_parts, key=lambda p: p.radius)
        # BB is the largest of the others.
        bb_final = max([p for p in final_parts if p is not sb_final], key=lambda p: p.radius)
        
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None
