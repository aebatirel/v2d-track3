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
        
        # Find the L-corner.
        fence_pts = []
        for fp in fence_parts:
            fence_pts.extend(fp.P)
        fence_pts = np.array(fence_pts)[:, :2]
        
        xmin, ymin = np.min(fence_pts, axis=0)
        xmax, ymax = np.max(fence_pts, axis=0)
        
        w_bb = bb.radius * 2
        t_center = None
        c_int = None
        
        # Internal corner (cx, cy) and the target center T based on the 4 outer corners of the fence.
        configs = [
            ((xmin, ymin), (xmin + 0.01, ymin + 0.01), (1, 1)),
            ((xmin, ymax), (xmin + 0.01, ymax - 0.01), (1, -1)),
            ((xmax, ymin), (xmax - 0.01, ymin + 0.01), (-1, 1)),
            ((xmax, ymax), (xmax - 0.01, ymax - 0.01), (-1, -1)),
        ]
        
        for (ox, oy), (cx, cy), (sx, sy) in configs:
            tx = cx + (w_bb / 2) * sx
            ty = cy + (w_bb / 2) * sy
            dist = np.sqrt(tx**2 + ty**2)
            az = np.arctan2(ty, tx)
            # Target: 20-22.5 cm, az -28 to +8 deg.
            if 0.18 <= dist <= 0.24 and np.radians(-35) <= az <= np.radians(15):
                t_center = np.array([tx, ty])
                c_int = np.array([cx, cy])
                break
        
        if t_center is None:
            return s.fail('perception')

    # Identify wall normals.
    # Both normals n_back and n_side point into the room (away from walls).
    # T = c_int + (w_bb/2)*n_back + (w_bb/2)*n_side.
    # The back wall normal n_back is the one most aligned with T (faces the arm's base).
    
    # Find the two principal directions of the fence.
    axes = []
    for fp in fence_parts:
        axes.append(fp.axis)
    
    # Use a simple cluster to find the two directions.
    v1 = np.array([0.0, 0.0])
    v2 = np.array([0.0, 0.0])
    
    # The walls are roughly aligned with the world axes if the fence is aligned.
    # Let's use the bounding box axes as candidates.
    candidates = [np.array([1, 0]), np.array([-1, 0]), np.array([0, 1]), np.array([0, -1])]
    
    # n_back and n_side must be perpendicular and their sum must align with T - c_int.
    diff = t_center - c_int
    n_back = None
    n_side = None
    
    for cb in candidates:
        # Assume cb is n_back.
        # Then n_side must be the candidate perpendicular to cb that also has a positive dot product with diff.
        if abs(np.dot(cb, diff)) > 0.01: # cb is plausible
            for cs in candidates:
                if abs(np.dot(cb, cs)) < 0.01 and np.dot(cs, diff) > 0:
                    # Check if cb + cs is roughly in the direction of diff.
                    sum_v = cb + cs
                    if np.dot(sum_v, diff) > 0:
                        # n_back is the one most parallel to T.
                        if abs(np.dot(cb, t_center / np.linalg.norm(t_center))) > abs(np.dot(cs, t_center / np.linalg.norm(t_center))):
                            n_back, n_side = cb, cs
                            break
        if n_back is not None: break

    if n_back is None:
        # Fallback to axis-aligned based on target.
        n_back = np.array([1.0, 0.0]) if t_center[0] > 0 else np.array([-1.0, 0.0])
        n_side = np.array([0.0, 1.0]) if t_center[1] > 0 else np.array([0.0, -1.0])

    # Pushing Phase.
    r.open(0.0)
    push_z = 0.02
    margin = 0.01
    
    # Strategy: Push 1 toward back wall, Push 2 toward side wall.
    with step(r, 'push_back') as s1:
        sc_curr = see(r)
        bb_curr = max(sc_curr.all(), key=lambda p: p.radius)
        c_curr = np.array(bb_curr.center)
        
        d1 = -n_back
        # Target center for push 1: T + (offset along n_side).
        c_prime = t_center + np.dot(c_curr - t_center, n_side) * n_side
        
        # TCP: start behind the box, move to end behind the box.
        offset = (w_bb / 2 + margin) * (-d1)
        tcp_start = c_curr + offset
        tcp_end = c_prime + offset
        
        az_pads = np.arctan2(d1[1], d1[0]) + np.pi/2
        rot = topdown_R(az_pads)
        
        try:
            r.move_line(np.append(tcp_start, push_z), rot, 1.0)
            r.move_line(np.append(tcp_end, push_z), rot, 2.0)
        except Exception:
            return s1.fail('unreachable')
        r.home()

    with step(r, 'push_side') as s2:
        sc_curr = see(r)
        bb_curr = max(sc_curr.all(), key=lambda p: p.radius)
        c_curr = np.array(bb_curr.center)
        
        d2 = -n_side
        # Target center for push 2: T.
        c_final = t_center
        
        offset = (w_bb / 2 + margin) * (-d2)
        tcp_start = c_curr + offset
        tcp_end = c_final + offset
        
        az_pads = np.arctan2(d2[1], d2[0]) + np.pi/2
        rot = topdown_R(az_pads)
        
        try:
            r.move_line(np.append(tcp_start, push_z), rot, 1.0)
            r.move_line(np.append(tcp_end, push_z), rot, 2.0)
        except Exception:
            return s2.fail('unreachable')
        r.home()

    # Stacking Phase.
    with step(r, 'stack') as s_stack:
        sc_final = see(r)
        final_parts = sc_final.all()
        if len(final_parts) < 2:
            return s_stack.fail('perception')
        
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

