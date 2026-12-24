from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        # Identify big and small boxes by size
        # Big box: 10.5-12 cm square; Small box: 3.0-3.6 cm cube
        all_blocks = sc.all('block')
        big_box = None
        small_box = None
        
        # Sort blocks by size to differentiate
        sorted_blocks = sorted(all_blocks, key=lambda p: p.length * p.width, reverse=True)
        
        if len(sorted_blocks) < 2:
            return s.fail('perception')
        
        # The big box is the largest block that isn't the fence.
        # The fence is likely seen as a block (or multiple) and is usually the largest overall object.
        # However, the fence is an L-shape, and the big box is a square.
        # The big box size is ~11cm. The fence is ~14cm on one side and ~11cm on the other.
        # Let's identify by looking for a block that is roughly 11cm square.
        for b in sorted_blocks:
            if 0.10 < b.length < 0.13 and 0.10 < b.width < 0.13:
                big_box = b
                break
        
        for b in sorted_blocks:
            if 0.02 < b.length < 0.04 and 0.02 < b.width < 0.04:
                small_box = b
                break
        
        if big_box is None or small_box is None:
            # Fallback: assume largest is fence, second is big, third is small
            if len(sorted_blocks) >= 3:
                big_box = sorted_blocks[1]
                small_box = sorted_blocks[2]
            else:
                return s.fail('perception')

        # Find the fence by excluding the boxes
        fence_parts = [p for p in sc.parts if p != big_box and p != small_box]
        if not fence_parts:
            return s.fail('perception')
        
        # Combine fence points to find the L-shape corner
        P_fence = np.concatenate([p.P for p in fence_parts])
        
        # Simple bounding box of the fence to find the outer corner
        # Since the fence is an L-shape and the back wall faces the robot, 
        # we can estimate the corner.
        min_p = np.min(P_fence, axis=0)
        max_p = np.max(P_fence, axis=0)
        
        # The L-fence outer corner is typically the point furthest from the robot's base
        # for the back wall, and at one end for the side wall.
        # Based on task: back wall faces the arm's base.
        # Let's find the center of the fence and use the bounding box.
        corners = [
            np.r_[min_p[0], min_p[1]],
            np.r_[min_p[0], max_p[1]],
            np.r_[max_p[0], min_p[1]],
            np.r_[max_p[0], max_p[1]],
        ]
        # The outer corner is the one where both walls meet. 
        # In an L-shape, this corner is part of the object.
        # We check which bounding box corner has points of the fence nearby.
        P_outer = None
        for c in corners:
            if np.any(np.linalg.norm(P_fence[:, :2] - c, axis=1) < 0.02):
                # We need the one that is the "outer" vertex of the L.
                # The other three corners might also have points.
                # The outer corner is the one that has two walls extending from it.
                P_outer = c
                break
        
        if P_outer is None:
            return s.fail('perception')
            
        # Determine wall directions.
        # Back wall is roughly square to the arm's base (radial vector).
        radial = P_outer / np.linalg.norm(P_outer)
        # Wall axes are along the bounding box.
        u_axis = np.r_[1.0, 0.0]
        v_axis = np.r_[0.0, 1.0]
        
        # The two walls are along the axes of the bounding box from P_outer.
        # We check which of the 4 directions from P_outer have fence points.
        dirs = [u_axis, -u_axis, v_axis, -v_axis]
        wall_dirs = []
        for d in dirs:
            # Check if there are points along this direction from P_outer
            projections = np.dot(P_fence[:, :2] - P_outer, d)
            if np.any((projections > 0.02) & (projections < 0.15)):
                wall_dirs.append(d)
        
        if len(wall_dirs) < 2:
            return s.fail('perception')
            
        # wall_dirs[0] and [1] are the directions along the walls starting from P_outer.
        # The inner corner is P_outer + 0.01*n1 + 0.01*n2 where n are normals pointing inside.
        # Normal to a 2D vector (x, y) is (-y, x) or (y, -x).
        def get_inner_normal(d, fence_pts):
            n1 = np.r_[-d[1], d[0]]
            n2 = np.r_[d[1], -d[0]]
            # Normal pointing inside the L-shape will have more points in its direction.
            p1 = np.dot(fence_pts[:, :2] - P_outer, n1)
            p2 = np.dot(fence_pts[:, :2] - P_outer, n2)
            return n1 if np.mean(p1) > np.mean(p2) else n2

        n_back = get_inner_normal(wall_dirs[0], P_fence)
        n_side = get_inner_normal(wall_dirs[1], P_fence)
        
        P_inner = P_outer + 0.01 * n_back + 0.01 * n_side
        w_big = big_box.length
        c_target = P_inner + (w_big / 2) * n_back + (w_big / 2) * n_side

    # --- Pushing the Big Box ---
    # Use closed gripper as a pusher
    r.open(0.0)
    push_z = 0.02
    
    # Push strategy: 
    # 1. Push the box towards the back wall.
    # 2. Push the box towards the side wall.
    # This sequence helps align it with the corner.
    
    with step(r, 'push_1') as s1:
        # Push from opposite of back wall towards target
        start_pos = big_box.center - 0.05 * n_back
        end_pos = c_target - 0.05 * n_back
        r.move_line(np.r_[start_pos, push_z + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[start_pos, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[end_pos, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[end_pos, push_z + 0.05], topdown_R(0), 1.0)

    with step(r, 'push_2') as s2:
        # Look again to find the updated big box position
        sc2 = see(r)
        big_box_now = sc2.find('block', near=c_target) or sc2.find('block', near=big_box.center)
        if big_box_now is None:
            return s2.fail('perception')
        
        # Push towards the side wall
        start_pos = big_box_now.center - 0.05 * n_side
        end_pos = c_target - 0.05 * n_side
        r.move_line(np.r_[start_pos, push_z + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[start_pos, push_z], topdown_R(0), 0.5)
        r.move_line(np.r_[end_pos, push_z], topdown_R(0), 2.0)
        r.move_line(np.r_[end_pos, push_z + 0.05], topdown_R(0), 1.0)

    # --- Placing the Small Box ---
    with step(r, 'stacking') as s3:
        sc3 = see(r)
        # The big box is the base
        base = sc3.find('block', near=c_target)
        # The small box is the remaining block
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

