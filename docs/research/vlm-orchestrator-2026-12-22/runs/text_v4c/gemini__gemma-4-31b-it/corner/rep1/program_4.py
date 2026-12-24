from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and stack a small box on top.
    The big box is too wide to be picked up and must be pushed.
    """
    
    # 1. Perception: Identify the big box, small box, and fence.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the big box: it's roughly square and ~11cm.
        # In the logs, the big box and the fence both appeared as 'tray'.
        trays = sc.all('tray')
        big_box = None
        fence_parts = []
        for t in trays:
            if t.length is not None and t.width is not None:
                # Big box is roughly square
                if abs(t.length - t.width) < 0.02:
                    big_box = t
                else:
                    fence_parts.append(t)
        
        # If not identified as tray, check blocks.
        if big_box is None:
            blocks = sc.all('block')
            # Only one block should be the small one, unless the big box is seen as a block.
            # But a 12cm box usually fits 'tray'.
            pass

        # Identify small box: it's the only block (or the smallest part).
        small_box = sc.find('block')
        
        # Identify fence: it could be one 'tray' or multiple 'board'/'tray' parts.
        boards = sc.all('board')
        fence_parts.extend(boards)
        
        if big_box is None or small_box is None or not fence_parts:
            # Fallback: if everything is a 'tray', use sizes.
            if len(trays) >= 2:
                # Sort by how square they are.
                trays_sorted = sorted(trays, key=lambda t: abs(t.length - t.width) if t.length else 1)
                big_box = trays_sorted[0]
                fence_parts = trays_sorted[1:]
            else:
                return s.fail('perception')

    # 2. Determine the target corner of the fence.
    # Fence layout: back wall is roughly square to arm reach (x = const).
    # Side wall is perpendicular (y = const).
    # The inner corner of the L-shape is one of the corners of the fence's bounding box.
    
    # Calculate the combined bounding box of all fence parts.
    all_fence_pts = []
    for p in fence_parts:
        all_fence_pts.extend(p.P)
    
    if not all_fence_pts:
        return s.fail('perception')
        
    pts = np.array(all_fence_pts)
    x_min, x_max = np.min(pts[:, 0]), np.max(pts[:, 0])
    y_min, y_max = np.min(pts[:, 1]), np.max(pts[:, 1])
    
    # The target region is R ~ 0.21, az ~ -10 deg.
    # The back wall is the 'far' wall (max x).
    # The side wall is either the min y or max y.
    # We check which of these two corners is closer to the target region center [0.21, 0].
    corner1 = np.array([x_max, y_min])
    corner2 = np.array([x_max, y_max])
    
    target_region = np.array([0.21, 0.0])
    if np.linalg.norm(corner1 - target_region) < np.linalg.norm(corner2 - target_region):
        corner = corner1
        # Target center is inside the fence corner.
        # Box is pushed from the side; it will be flush against x_max and y_min.
        # Target center: x = x_max - W/2, y = y_min + W/2.
    else:
        corner = corner2
        # Target center: x = x_max - W/2, y = y_max - W/2.
        
    W = big_box.radius * 2 # Approx 0.11m
    if corner is corner1:
        C_target = np.array([x_max - W/2, y_min + W/2])
    else:
        C_target = np.array([x_max - W/2, y_max - W/2])

    # 3. Push the big box into the corner.
    # We push along the vector from current center to target center.
    C_box = np.array(big_box.center)
    v_push = C_target - C_box
    dist = np.linalg.norm(v_push)
    if dist < 0.01:
        # Already basically there.
        pass
    else:
        u_push = v_push / dist
        
        with step(r, 'push_box') as s:
            # TCP starts behind the box and pushes it towards and slightly past the target.
            # To ensure it's flush, we push a bit further than the center.
            tcp_start = (C_box - 0.03 * u_push) - (W/2) * u_push
            tcp_end = (C_target + 0.02 * u_push) - (W/2) * u_push
            
            r_rot = topdown_R(np.arctan2(u_push[1], u_push[0]) + np.pi/2)
            
            # Approach
            r.move_line([*tcp_start, 0.02], r_rot, 1.0)
            # Push
            r.move_line([*tcp_end, 0.02], r_rot, 2.0)
            r.home()

    # 4. Stack the small box on top of the big box.
    with step(r, 'stack_small') as s:
        # Re-see the scene to get the updated position of the big box.
        sc = see(r)
        # Find big box again. It's the tray near the target corner.
        big_box_final = None
        for p in sc.all('tray'):
            if np.linalg.norm(np.array(p.center) - C_target) < 0.1:
                big_box_final = p
                break
        if big_box_final is None:
            # Try searching for the largest part in the region.
            big_box_final = sc.find('tray', near=C_target, within=0.15)
        
        if big_box_final is None:
            return s.fail('perception')
            
        small_box_final = sc.find('block')
        if small_box_final is None:
            return s.fail('perception')
            
        # Define placement on top of the big box.
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

ACTION: TEST
