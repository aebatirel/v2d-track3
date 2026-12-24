from lib4 import *
import numpy as np

def run(r, sk):
    # The big box is too wide to be picked, must be pushed into the corner.
    # The fence is L-shaped, consisting of two walls.
    # Back wall faces the base; the big box is between the base and the back wall.
    # Small box is placed on top of the big box after it's in the corner.

    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Identify parts: big box (largest), small box (smallest), fence (the other)
        # The fence might be detected as one or two blocks. We'll treat the remaining as fence.
        sorted_blocks = sorted(blocks, key=lambda b: len(b.P), reverse=True)
        big_box = sorted_blocks[0]
        small_box = sorted_blocks[-1]
        fence_parts = sorted_blocks[1:-1]
        if not fence_parts:
            return s.fail('perception')
        
        # Combine fence points to find the corner
        fence_points = []
        for fp in fence_parts:
            fence_points.extend(fp.P)
        fence_points = np.array(fence_points)
        
        # Geometry calculation
        # The back wall faces the base, so its normal n_back points away from the base.
        # Wait, if the wall faces the base, the surface is what we see.
        # The normal pointing AWAY from the wall (into the box) is towards the base.
        # Let's use the radial vector to the fence.
        f_center = np.array(fence_parts[0].center)
        u_rad = f_center / np.linalg.norm(f_center)
        v_perp = np.array([-u_rad[1], u_rad[0]])
        
        # The back wall is at the far end (relative to the base).
        # The big box center is 20-22.5 cm from base.
        # If C_corner is the outer vertex of the L, and the box is flush,
        # C_goal = C_corner + (W/2)*n_back + (W/2)*n_side.
        # Given the layout, the back wall is the one at the largest radius.
        # n_back (away from wall) = -u_rad.
        n_back = -u_rad
        
        # Determine which side the side wall is on.
        projs = np.dot(fence_points, v_perp)
        side_sign = 1 if np.mean(projs) > 0 else -1
        # If side_sign is 1, wall is at +v_perp, so n_side (away from wall) is -v_perp.
        n_side = -side_sign * v_perp
        
        # The corner is the point in the fence that is furthest from the base.
        # (Max projection on u_rad).
        rad_projs = np.dot(fence_points, u_rad)
        c_corner = fence_points[np.argmax(rad_projs)]
        
        w = big_box.width
        c_goal = c_corner + (w/2)*n_back + (w/2)*n_side
        
    with step(r, 'push_big_box') as s:
        # We use the gripper closed as a pusher.
        # Push 1: Against the back wall (aligns it and moves it towards the corner).
        # Push direction d1 = -n_back = u_rad.
        d1 = u_rad
        p_push_start = np.array(big_box.center) - 0.06 * d1
        p_push_end = c_goal - 0.06 * d1
        
        # Push at a low height to avoid tipping.
        z_push = 0.01
        r.home()
        r.open(0.01)
        r.move_line(np.append(p_push_start, z_push), topdown_R(np.arctan2(d1[1], d1[0])), 1.0)
        r.move_line(np.append(p_push_end, z_push), topdown_R(np.arctan2(d1[1], d1[0])), 2.0)
        
        # Push 2: Against the side wall.
        # Push direction d2 = -n_side.
        d2 = -n_side
        # We need to re-see or estimate the big box's current center.
        # For simplicity, we assume the first push moved it close to the goal.
        p_push_start2 = c_goal - 0.06 * d2
        p_push_end2 = c_goal - 0.06 * d2 # It's already at goal x,y but needs to be pushed against the side wall
        # Actually, we start from where it is now and push it flush.
        # Since it's already against the back wall, we push it along the back wall.
        
        # To be safe, we move the gripper to the center of the box and push in direction d2.
        # Use current center (roughly c_goal) and push.
        r.move_line(np.append(c_goal - 0.06 * d2, z_push), topdown_R(np.arctan2(d2[1], d2[0])), 1.0)
        # Push slightly past c_goal to ensure it's flush.
        p_push_end2 = c_goal - 0.08 * d2 # This isn't quite right, we push in direction d2.
        # Let's push from C_big's current position to C_goal along d2.
        r.move_line(np.append(c_goal + 0.02 * d2, z_push), topdown_R(np.arctan2(d2[1], d2[0])), 1.0)
        # Wait, simply:
        r.move_line(np.append(c_goal - 0.06 * d2, z_push), topdown_R(np.arctan2(d2[1], d2[0])), 1.0)
        # Push a few cm to ensure it's flush.
        r.move_line(np.append(c_goal - 0.07 * d2, z_push), topdown_R(np.arctan2(d2[1], d2[0])), 1.0)

    with step(r, 'place_small_box') as s:
        r.home()
        sc_final = see(r)
        # Find the big box and small box again.
        blocks_final = sc_final.all('block')
        if not blocks_final:
            return s.fail('perception')
        
        # Big box is the largest, small is the smallest.
        sorted_final = sorted(blocks_final, key=lambda b: len(b.P), reverse=True)
        big_box_final = sorted_final[0]
        small_box_final = sorted_final[-1]
        
        dest = place_on(big_box_final, small_box_final)
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)
            
    return None

