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
        
        w_bb = bb.radius * 2
        t_center = None
        sx, sy = 0, 0
        ox, oy = 0, 0
        
        # Target center T is expected at dist 0.20-0.225 and az -28 to +8 deg.
        # Test the 4 possible outer corner combinations.
        configs = [
            ((xmin, ymin), 1, 1),
            ((xmin, ymax), 1, -1),
            ((xmax, ymin), -1, 1),
            ((xmax, ymax), -1, -1),
        ]
        
        for (cx, cy), tx_s, ty_s in configs:
            tx = cx + (0.01 + w_bb / 2) * tx_s
            ty = cy + (0.01 + w_bb / 2) * ty_s
            dist = np.sqrt(tx**2 + ty**2)
            az = np.arctan2(ty, tx)
            if 0.17 <= dist <= 0.26 and np.radians(-45) <= az <= np.radians(25):
                t_center = np.array([tx, ty])
                sx, sy = tx_s, ty_s
                ox, oy = cx, cy
                break
        
        if t_center is None:
            return s.fail('perception')

    # Determine which wall is the "back" wall (the one more perpendicular to the arm's reach).
    # Wall X is at x = ox, Wall Y is at y = oy.
    # Reach vector is t_center.
    t_unit = t_center / np.linalg.norm(t_center)
    # Wall directions are (sx, 0) and (0, sy).
    # Back wall is the one where the dot product with reach is smaller.
    if abs(np.dot(t_unit, [sx, 0])) < abs(np.dot(t_unit, [0, sy])):
        back_wall_axis = 'x' # Wall X is back
    else:
        back_wall_axis = 'y' # Wall Y is back

    # Pushing Phase.
    r.open(0.0)  # Use closed gripper as a blunt pusher.
    push_z = 0.02 
    margin = 0.01
    
    # We push against the back wall first, then the side wall.
    # To push against Wall Y: push in direction (0, -sy).
    # To push against Wall X: push in direction (-sx, 0).
    push_sequence = []
    if back_wall_axis == 'x':
        push_sequence = [('x', -sx, 0), ('y', 0, -sy)]
    else:
        push_sequence = [('y', 0, -sy), ('x', -sx, 0)]

    for axis, dx, dy in push_sequence:
        with step(r, f'push_{axis}') as s_push:
            # Update BB position.
            sc_curr = see(r)
            bb_curr = max(sc_curr.all(), key=lambda p: p.radius)
            c_curr = np.array(bb_curr.center)
            
            push_dir = np.array([dx, dy])
            # TCP start: behind the box relative to the push direction.
            tcp_start = c_curr - push_dir * (w_bb / 2 + margin)
            # TCP end: behind the target center.
            tcp_end = t_center - push_dir * (w_bb / 2 + margin)
            
            # Gripper azimuth: jaw opening should be perpendicular to push direction.
            # Push direction is the normal to the face we are pushing.
            # The pads are perpendicular to the opening.
            az_pads = np.arctan2(dy, dx) + np.pi/2
            rot = topdown_R(az_pads)
            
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
        
        # SB is the smallest.
        sb_final = min(final_parts, key=lambda p: p.radius)
        # BB is the largest of the others.
        bb_final = max([p for p in final_parts if p is not sb_final], key=lambda p: p.radius)
        
        # Place small box on top of big box.
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)
            
    return None

ACTION: TEST
