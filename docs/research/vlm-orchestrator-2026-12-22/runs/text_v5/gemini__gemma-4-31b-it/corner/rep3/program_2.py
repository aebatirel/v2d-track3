from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked up; it must be pushed.
    """
    with step(r, 'perception_1') as s:
        sc = see(r)
        # Identify parts based on size.
        # Big box: ~11cm square. Small box: ~3cm cube. Fence: L-shaped, bounding box ~19cm.
        all_parts = sc.parts
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Sort by size (area of bounding box)
        sorted_parts = sorted(all_parts, key=lambda p: p.length * p.width, reverse=True)
        
        # The fence is the largest part (L-shape bounding box is largest)
        # The big box is the second largest (11x11)
        # The small box is the smallest (3x3)
        fence = sorted_parts[0]
        big_box = sorted_parts[1]
        small_box = sorted_parts[-1]
        
        # Verify identities
        if big_box.kind == 'block' and big_box.box:
            w_big = big_box.box.size[0]
        else:
            w_big = big_box.length

        # --- Find the corner of the fence ---
        # The fence is L-shaped. The outer vertex is the corner of its bounding box furthest from the base.
        # Bounding box dimensions and axes
        f_center = fence.center
        f_u = fence.axis
        f_v = np.r_[-f_u[1], f_u[0]] # perpendicular axis
        f_l = fence.length
        f_w = fence.width
        
        corners = []
        for su in [1, -1]:
            for sv in [1, -1]:
                corners.append(f_center + su * (f_l / 2) * f_u + sv * (f_w / 2) * f_v)
        
        # Outer vertex is the corner furthest from the robot base (0,0)
        outer_vertex = max(corners, key=lambda p: np.linalg.norm(p))
        
        # The back wall faces the base. Its normal n_back points roughly from the wall to the base.
        # But for the target calculation, we need n_back and n_side to point INTO the scene (away from the walls).
        # The outer vertex V is the junction. The inner corner is V + 0.01*n_back + 0.01*n_side.
        # n_back is the unit vector from the back wall to the scene.
        # One of the axes of the bounding box (f_u or f_v) is aligned with the back wall.
        # The back wall's normal is roughly -f_center / |f_center|.
        approx_n_back = -f_center / np.linalg.norm(f_center)
        
        # Determine which axis of the bounding box is the back wall
        if abs(np.dot(f_u, approx_n_back)) < abs(np.dot(f_v, approx_n_back)):
            # Back wall is along f_u, normal is along f_v
            back_axis, side_axis = f_u, f_v
        else:
            # Back wall is along f_v, normal is along f_u
            back_axis, side_axis = f_v, f_u
            
        # Now, find which directions n_back and n_side point into the scene from the outer vertex.
        # The outer vertex V is f_center + su*(l/2)*u + sv*(w/2)*v.
        # The inner corner is V - (wall_thickness)*u_out - (wall_thickness)*v_out.
        # Let's find su, sv for the outer_vertex.
        diff = outer_vertex - f_center
        su = np.sign(np.dot(diff, f_u)) if abs(np.dot(diff, f_u)) > 0.01 else 1
        sv = np.sign(np.dot(diff, f_v)) if abs(np.dot(diff, f_v)) > 0.01 else 1
        
        # The walls are the edges of the bounding box. 
        # Normals pointing INTO the scene from the outer vertex are opposite to the direction of the vertex.
        n_back_dir = -su * f_u if abs(np.dot(f_u, approx_n_back)) < abs(np.dot(f_v, approx_n_back)) else -sv * f_v
        n_side_dir = -sv * f_v if abs(np.dot(f_u, approx_n_back)) < abs(np.dot(f_v, approx_n_back)) else -su * f_u
        
        # Re-verify n_back_dir points roughly towards the base (though the normal points INTO the scene, 
        # the back wall faces the base, so the space it encloses is towards the base).
        # Actually, the target center is InnerCorner + (w_big/2)*n_back + (w_big/2)*n_side.
        # The inner corner is outer_vertex + 0.01*n_back_dir + 0.01*n_side_dir.
        
        wall_thick = 0.01
        inner_corner = outer_vertex + wall_thick * n_back_dir + wall_thick * n_side_dir
        c_target = inner_corner + (w_big / 2) * n_back_dir + (w_big / 2) * n_side_dir

    # --- Pushing the Big Box ---
    # The big box is too wide to pick. Use closed gripper as a pusher.
    r.open(0.0)
    push_h = 0.02 # Push at 2cm height (below the top of the 3cm box)
    
    # 1. Push towards the back wall to align it
    with step(r, 'push_back') as s_push1:
        # Gripper should be on the side of the box opposite to n_back_dir
        p_start = big_box.center + (w_big / 2) * (-n_back_dir) + np.r_[0, 0, push_h]
        p_end = c_target + (w_big / 2) * (-n_back_dir) + np.r_[0, 0, push_h]
        
        r.move_line(p_start + np.r_[0, 0, 0.05], topdown_R(0), 1.0)
        r.move_line(p_start, topdown_R(0), 1.0)
        r.move_line(p_end, topdown_R(0), 2.0)

    # Look again to update big box position
    sc = see(r)
    big_box = sc.find('tray') or sc.find('block', near=c_target) # Big box is likely the tray
    if big_box is None:
        return s_push1.fail('perception')

    # 2. Push towards the side wall to corner it
    with step(r, 'push_side') as s_push2:
        p_start = big_box.center + (w_big / 2) * (-n_side_dir) + np.r_[0, 0, push_h]
        p_end = c_target + (w_big / 2) * (-n_side_dir) + np.r_[0, 0, push_h]
        
        r.move_line(p_start + np.r_[0, 0, 0.05], topdown_R(0), 1.0)
        r.move_line(p_start, topdown_R(0), 1.0)
        r.move_line(p_end, topdown_R(0), 2.0)

    # --- Stacking the Small Box ---
    with step(r, 'stacking') as s_stack:
        sc = see(r)
        # Find big box again (it's the base now)
        base = sc.find('tray') or sc.find('block', near=c_target)
        # Find small box
        small = sc.find('block', exclude=(base,))
        if base is None or small is None:
            return s_stack.fail('perception')
        
        dest = place_on(base, small)
        held, why = pick_for(r, small, dest)
        if held is None:
            return s_stack.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)

    return None

ACTION: TEST
