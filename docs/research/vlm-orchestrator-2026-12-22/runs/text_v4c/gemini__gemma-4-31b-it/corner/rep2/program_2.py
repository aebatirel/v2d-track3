from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls,
    and put a small box on top of it.
    """

    with step(r, 'perception') as s:
        # The big box and fence walls are low and long, so they are detected as 'tray'.
        # The small box is a 'block'.
        sc = see(r)
        trays = sc.all('tray')
        blocks = sc.all('block')
        
        if not trays or not blocks:
            return s.fail('perception')

        # Big box is a square tray (~11cm x 11cm).
        # Fence walls are long and thin (though in practice they might be detected as wider).
        # The big box is the tray that is most square.
        big_box = max(trays, key=lambda t: 1.0 / (abs(t.length - t.width) + 0.01))
        
        # The other trays make up the fence.
        fence_parts = [t for t in trays if t != big_box]
        if not fence_parts:
            return s.fail('perception')
            
        # Small box is the block.
        small_box = sc.find('block')
        if small_box is None:
            return s.fail('perception')

        # Combine fence points to find the corner.
        fence_points = []
        for fp in fence_parts:
            fence_points.extend(fp.P)
        P_fence = np.array(fence_points)
        
        # The corner is the point in the fence furthest from the base.
        # (The back wall is furthest, and the side wall runs from there towards the base).
        dist_sq = np.sum(P_fence**2, axis=1)
        C_corner = P_fence[np.argmax(dist_sq)]
        
        # Normal to the back wall (points from wall towards the base/box).
        u_rad = C_corner / np.linalg.norm(C_corner)
        n_back = -u_rad
        
        # Normal to the side wall.
        v_perp = np.array([-u_rad[1], u_rad[0]])
        # Check which side the fence points are on.
        projs = np.dot(P_fence - C_corner, v_perp)
        side_sign = 1 if np.mean(projs) > 0 else -1
        n_side = -side_sign * v_perp
        
        # Goal center for the big box (flush in corner).
        w = big_box.width
        C_goal = C_corner + (w/2) * n_back + (w/2) * n_side
        
        s.note(c_goal=C_goal, n_back=n_back, n_side=n_side)

    with step(r, 'push_big_box') as s:
        # Close gripper to use as a pusher.
        # We push the box first against the back wall, then along it to the side wall.
        z_push = 0.02 # Approx mid-height of the box (3-3.8cm).
        
        # Start by moving to a point behind the big box relative to the back wall.
        C_box = np.array(big_box.center)
        p_approach = C_box - 0.07 * n_back
        
        r.home()
        r.open(0.01)
        r.move_line(np.append(p_approach, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 1.0)
        r.close(0.0)
        
        # Push 1: Push the box flush against the back wall.
        # We push towards C_goal along the n_back direction.
        p_push1_end = C_goal - 0.07 * n_back
        r.move_line(np.append(p_push1_end, z_push), topdown_R(np.arctan2(n_back[1], n_back[0])), 2.0)
        
        # Push 2: Push the box flush against the side wall.
        # Now the box is against the back wall. We move the pusher to the side of the box
        # and push it in the n_side direction.
        p_push2_start = C_goal - 0.07 * n_side
        p_push2_end = C_goal - 0.03 * n_side # Push a bit deeper to ensure it's flush
        
        # Lift slightly to avoid dragging while repositioning.
        r.move_line(np.append(p_push2_start, z_push + 0.02), topdown_R(np.arctan2(n_side[1], n_side[0])), 1.0)
        r.move_line(np.append(p_push2_start, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 0.5)
        r.move_line(np.append(p_push2_end, z_push), topdown_R(np.arctan2(n_side[1], n_side[0])), 2.0)
        
        r.home()

    with step(r, 'stack_small_box') as s:
        # The big box has moved, so we look again to find its new center.
        sc_final = see(r)
        trays_final = sc_final.all('tray')
        if not trays_final:
            return s.fail('perception')
        
        # Identify big box again as the most square tray.
        big_box_final = max(trays_final, key=lambda t: 1.0 / (abs(t.length - t.width) + 0.01))
        small_box_final = sc_final.find('block')
        
        if small_box_final is None:
            return s.fail('perception')
            
        # Place the small box on top of the big box.
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
