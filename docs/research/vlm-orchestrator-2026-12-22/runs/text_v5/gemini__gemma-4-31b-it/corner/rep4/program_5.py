from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide for the gripper, so it must be pushed.
    The fence consists of two walls meeting at a right angle.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # We expect a small box (block), a big box (tray/block), and a fence (tray/block).
        # Based on tests, big box and fence often appear as 'tray'.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')

        # 1. The small box is the smallest one.
        small_box = min(candidates, key=lambda p: p.length)
        
        # 2. The big box is square-ish and around 11 cm.
        others = [p for p in candidates if p != small_box]
        # The big box is square, the fence is long.
        # Big box: length 10.5-12 cm, square-ish.
        # Fence: length approx 15-20 cm, L-shaped.
        big_box = min(others, key=lambda p: abs(p.length - p.width))
        
        # 3. The remaining part is the fence.
        fence = [p for p in others if p != big_box][0]

        # Identify the inner corner of the L-shaped fence.
        # The outer corner O is the corner of the bounding box furthest from the base.
        # P contains the points of the fence.
        P = np.array(fence.P)
        xmin, ymin = np.min(P[:, 0]), np.min(P[:, 1])
        xmax, ymax = np.max(P[:, 0]), np.max(P[:, 1])
        
        corners = [
            np.array([xmin, ymin]),
            np.array([xmin, ymax]),
            np.array([xmax, ymin]),
            np.array([xmax, ymax])
        ]
        # The outer corner O is the one furthest from the arm's base (0,0).
        O = max(corners, key=lambda c: np.linalg.norm(c))
        
        # Signs for the orientation of the L
        sx = np.sign(O[0]) if O[0] != 0 else 1.0
        sy = np.sign(O[1]) if O[1] != 0 else 1.0
        
        # The inner corner C is the outer corner shifted by wall thickness (1 cm).
        # Since the L opens toward the base, the inner corner is closer to the base.
        C = O - 0.01 * np.array([sx, sy])
        
        # The goal for the big box's centre: flush against both walls.
        S = big_box.length
        p_goal = C - (S / 2.0) * np.array([sx, sy])
        
        # Push height: below the middle to prevent tipping (box is 3-4 cm tall).
        z_push = 0.018

    with step(r, 'push_big_box') as s:
        # Close gripper to use the TCP as a pusher.
        r.open(0.0)
        
        def perform_push(current_center, target_center, push_dir):
            # Push from the side opposite to the wall (pushing in push_dir).
            # The pusher (TCP) should be on the face of the box.
            # push_dir is (sx, 0) or (0, sy).
            offset = (S / 2.0) * push_dir
            tcp_start = current_center + offset
            tcp_end = target_center + offset
            
            # Approach, push, and back off.
            r.move_line(np.r_[tcp_start + 0.02 * push_dir, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end, z_push], topdown_R(0), T=2.0)
            r.move_line(np.r_[tcp_start + 0.02 * push_dir, z_push], topdown_R(0), T=1.0)

        # Strategy to corner the box:
        # 1. Push against the back wall (direction sx, 0).
        perform_push(np.array(big_box.center), p_goal, np.array([sx, 0]))
        
        # Re-see the box to update its center.
        sc_u = see(r)
        big_box_u = sc_u.get(big_box) or sc_u.find('tray', near=p_goal) or sc_u.find('block', near=p_goal)
        if big_box_u is None:
            return s.fail('perception')
        
        # 2. Push against the side wall (direction 0, sy).
        perform_push(np.array(big_box_u.center), p_goal, np.array([0, sy]))
        
        # 3. Final push against back wall to ensure it's flush and aligned.
        sc_u2 = see(r)
        big_box_u2 = sc_u2.get(big_box) or sc_u2.find('tray', near=p_goal) or sc_u2.find('block', near=p_goal)
        if big_box_u2:
            perform_push(np.array(big_box_u2.center), p_goal, np.array([sx, 0]))
        
        r.home()

    with step(r, 'place_small_box') as s:
        # Now place the small box on top of the big box.
        sc_final = see(r)
        big_box_f = sc_final.find('tray', near=p_goal) or sc_final.find('block', near=p_goal)
        small_box_f = sc_final.find('block', exclude=(big_box_f if big_box_f else big_box))
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        # Place the small box on top.
        dest = place_on(big_box_f, small_box_f)
        held, why = pick_for(r, small_box_f, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

