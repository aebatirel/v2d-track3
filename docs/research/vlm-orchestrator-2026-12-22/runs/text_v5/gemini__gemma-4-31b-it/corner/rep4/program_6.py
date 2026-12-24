from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be gripped, so we push it.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # Candidates for the small box, big box, and fence.
        # The big box and fence might be seen as 'block' or 'tray'.
        candidates = sc.all('block') + sc.all('tray')
        if len(candidates) < 3:
            return s.fail('perception')

        # 1. The small box is the smallest of the candidates.
        small_box = min(candidates, key=lambda p: p.length)
        
        # 2. Identify the big box and the fence among the others.
        others = [p for p in candidates if p != small_box]
        # The big box is square (length approx width) and ~11cm.
        # The fence is L-shaped and generally longer.
        big_box = min(others, key=lambda p: abs(p.length - p.width))
        
        # The remaining part is the fence.
        fence = [p for p in others if p != big_box][0]

        # Determine the target position for the big box using the fence's geometry.
        # The fence consists of two walls meeting at a right angle.
        # The outer corner O of the fence is the corner of its bounding box furthest from the base.
        P_fence = np.array(fence.P)
        xmin, ymin = np.min(P_fence[:, 0]), np.min(P_fence[:, 1])
        xmax, ymax = np.max(P_fence[:, 0]), np.max(P_fence[:, 1])
        
        corners = [
            np.array([xmin, ymin]),
            np.array([xmin, ymax]),
            np.array([xmax, ymin]),
            np.array([xmax, ymax])
        ]
        O = max(corners, key=lambda c: np.linalg.norm(c))
        
        # Signs indicate which quadrant the fence outer corner is in.
        sx = np.sign(O[0]) if O[0] != 0 else 1.0
        sy = np.sign(O[1]) if O[1] != 0 else 1.0
        
        # The inner corner C is the outer corner shifted by wall thickness (1 cm) towards the base.
        C = O - 0.01 * np.array([sx, sy])
        
        # The goal for the big box's center: flush against both walls.
        S = big_box.length
        p_goal = C - (S / 2.0) * np.array([sx, sy])
        
        # Height to push the box to avoid tipping (box height is 3-4 cm).
        z_push = 0.015

    with step(r, 'push_big_box') as s:
        # Close gripper to use the TCP as a pusher.
        r.open(0.0)
        
        def perform_push(current_center, target_center, push_dir):
            # To push the box in direction push_dir, TCP must be at the opposite face.
            # push_dir is a unit vector (sx, 0) or (0, sy).
            tcp_offset = -(S / 2.0) * push_dir
            tcp_start = current_center + tcp_offset
            tcp_end = target_center + tcp_offset
            
            # Approach, push, and back off.
            # Using topdown_R(0) for a standard orientation.
            r.move_line(np.r_[tcp_start - 0.02 * push_dir, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[tcp_start, z_push], topdown_R(0), T=0.5)
            r.move_line(np.r_[tcp_end, z_push], topdown_R(0), T=2.0)
            r.move_line(np.r_[tcp_start - 0.02 * push_dir, z_push], topdown_R(0), T=1.0)

        # Strategy to corner the box:
        # 1. Push against the back wall (direction sx, 0).
        perform_push(np.array(big_box.center), p_goal, np.array([sx, 0]))
        
        # Refresh view to update the box's actual position.
        sc_u = see(r)
        big_box_u = sc_u.get(big_box) or sc_u.find('block', near=p_goal) or sc_u.find('tray', near=p_goal)
        if big_box_u is None:
            return s.fail('perception')
        
        # 2. Push against the side wall (direction 0, sy).
        perform_push(np.array(big_box_u.center), p_goal, np.array([0, sy]))
        
        # 3. Final alignment push against the back wall.
        sc_u2 = see(r)
        big_box_u2 = sc_u2.get(big_box) or sc_u2.find('block', near=p_goal) or sc_u2.find('tray', near=p_goal)
        if big_box_u2:
            perform_push(np.array(big_box_u2.center), p_goal, np.array([sx, 0]))
        
        r.home()

    with step(r, 'place_small_box') as s:
        # Place the small box on top of the big box.
        sc_final = see(r)
        # Find big box near the goal and small box.
        big_box_f = sc_final.find('block', near=p_goal) or sc_final.find('tray', near=p_goal)
        small_box_f = sc_final.find('block', exclude=(big_box_f if big_box_f else None))
        
        if big_box_f is None or small_box_f is None:
            return s.fail('perception')
            
        # Create a Place on top of the big box.
        dest = place_on(big_box_f, small_box_f)
        
        # Pick the small box.
        held, why = pick_for(r, small_box_f, dest)
        if held is None:
            return s.fail(why)
            
        # Put the small box on the big box.
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

