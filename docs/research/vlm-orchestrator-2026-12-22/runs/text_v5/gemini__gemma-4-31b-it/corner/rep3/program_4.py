from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        # Identify parts by size. Fence is largest, big box second, small box third.
        # Use length * width as a proxy for area.
        parts = sorted(sc.parts, key=lambda p: p.length * p.width, reverse=True)
        if len(parts) < 3:
            return s.fail('perception')
        
        fence = parts[0]
        big_box = parts[1]
        small_box = parts[2]
        
        f_box = fence.box
        if f_box is None:
            return s.fail('perception')
        
        # --- Find the inner corner of the L-fence ---
        # The outer corner is the vertex of the bounding box furthest from the robot base.
        C_outer = max(f_box.corners, key=lambda p: np.linalg.norm(p))
        radial = C_outer / np.linalg.norm(C_outer)
        
        # Candidate directions along the walls from the outer corner.
        candidates = [f_box.u, -f_box.u, f_box.v, -f_box.v]
        
        # The side wall runs from the outer corner towards the robot base.
        dir_side = min(candidates, key=lambda c: np.dot(c, radial))
        
        # The back wall is the other axis of the L.
        # We choose the one perpendicular to dir_side that has most fence points along it.
        perps = [c for c in candidates if abs(np.dot(c, dir_side)) < 1e-3]
        dir_back = max(perps, key=lambda c: np.mean([np.dot(p - C_outer, c) for p in fence.P]))
        
        # The inner corner is shifted by the wall thickness (1cm) from the outer corner.
        # Since dir_side and dir_back are the vectors along the walls, 
        # the inner corner is C_outer + 0.01*dir_side + 0.01*dir_back.
        P_inner = C_outer + 0.01 * dir_side + 0.01 * dir_back
        
        # Get big box size (square).
        w_big = big_box.box.size[0] if big_box.box else big_box.length
        
        # Target center for the big box flush in the corner.
        c_target = P_inner + (w_big / 2) * dir_side + (w_big / 2) * dir_back

    # --- Pushing the Big Box ---
    # We use the closed gripper as a pusher.
    r.open(0.0)
    push_h = 0.02
    
    # Strategy: Push against the back wall first, then slide along it to the side wall.
    # This naturally aligns the box with both walls.
    # To push against the back wall, move in direction 'dir_side'.
    # To push against the side wall, move in direction 'dir_back'.
    
    with step(r, 'push_back') as s1:
        p_start1 = big_box.center - (w_big / 2) * dir_side
        p_end1 = c_target - (w_big / 2) * dir_side
        
        r.move_line(np.r_[p_start1, push_h + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start1, push_h], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end1, push_h], topdown_R(0), 2.0)
        r.move_line(np.r_[p_end1, push_h + 0.05], topdown_R(0), 1.0)

    # Update perception to find the big box's current position.
    sc2 = see(r)
    big_box_2 = sc2.find('block', near=c_target) or sc2.find('tray', near=c_target)
    if big_box_2 is None:
        return 'perception'

    with step(r, 'push_side') as s2:
        p_start2 = big_box_2.center - (w_big / 2) * dir_back
        p_end2 = c_target - (w_big / 2) * dir_back
        
        r.move_line(np.r_[p_start2, push_h + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start2, push_h], topdown_R(0), 1.0)
        r.move_line(np.r_[p_end2, push_h], topdown_R(0), 2.0)
        r.move_line(np.r_[p_end2, push_h + 0.05], topdown_R(0), 1.0)

    # --- Stacking the Small Box ---
    with step(r, 'stacking') as s3:
        sc3 = see(r)
        # Use the big box as the base for the small box.
        base = sc3.find('block', near=c_target) or sc3.find('tray', near=c_target)
        # The small box is the remaining block.
        small = sc3.find('block', exclude=(base,))
        if base is None or small is None:
            return s3.fail('perception')
        
        dest = place_on(base, small)
        held, why = pick_for(r, small, dest)
        if held is None:
            return s3.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s3.fail(why)

    return None

ACTION: TEST
