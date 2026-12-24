from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide for the gripper, so it must be pushed.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        # The big box, small box, and fence walls will likely be 'block' or 'board'.
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # 1. Identify the small box (the smallest candidate, approx 3-3.6 cm).
        small_box = min(all_parts, key=lambda p: p.length)
        
        # 2. Identify the big box (approx 10.5-12 cm).
        big_box = None
        for p in all_parts:
            if p != small_box and 0.10 < p.length < 0.14:
                big_box = p
                break
        if big_box is None:
            return s.fail('perception')
        
        # 3. Identify the fence parts.
        fence_parts = [p for p in all_parts if p != small_box and p != big_box]
        if not fence_parts:
            return s.fail('perception')
        
        # Find the back wall (roughly perpendicular to the radial vector from base)
        # and the side wall (roughly parallel to the radial vector).
        back_wall = None
        side_wall = None
        
        for p in fence_parts:
            # Radial vector from base to part center
            rad_v = np.array(p.center) / (np.linalg.norm(p.center) + 1e-6)
            # A wall is 'back' if its long axis is perpendicular to the radial vector.
            if abs(np.dot(p.axis, rad_v)) < 0.3:
                back_wall = p
            else:
                side_wall = p
        
        if back_wall is None or side_wall is None:
            # Fallback: just pick the first two fence parts if classification fails.
            if len(fence_parts) >= 2:
                back_wall, side_wall = fence_parts[0], fence_parts[1]
            else:
                return s.fail('perception')

        # Calculate Normals for pushing.
        # Back wall normal (pointing toward the robot)
        A_b = back_wall.axis
        N_b = np.array([-A_b[1], A_b[0]])
        rad_b = np.array(back_wall.center) / (np.linalg.norm(back_wall.center) + 1e-6)
        if np.dot(N_b, rad_b) < 0:
            N_b = -N_b
        
        # Side wall normal (pointing toward the robot)
        A_s = side_wall.axis
        N_s = np.array([-A_s[1], A_s[0]])
        # The side wall normal should point away from the corner.
        # The corner is the intersection of the wall lines.
        # To simplify: N_s should be roughly perpendicular to the back wall normal N_b.
        # We ensure N_s points "away" from the corner based on the big box position.
        # If the big box is "inside" the L, the push direction into the wall is -N_s.
        # We can check the relative position of the side wall to the back wall.
        # A more robust way: N_s is the one that points towards the robot's side of the wall.
        rad_s = np.array(side_wall.center) / (np.linalg.norm(side_wall.center) + 1e-6)
        if np.dot(N_s, rad_s) < 0:
            # This is a heuristic: the fence is generally in front of the robot.
            # But let's refine: N_s should be the normal that points away from the fence corner.
            pass 
        # Let's use the property that the box is placed between the arm and the fence.
        # We'll determine the push directions relative to the box and the walls.
        v_push_back = -N_b # Push towards the back wall
        
        # For the side wall, the push direction is either N_s or -N_s.
        # The correct push direction should move the box toward the side wall.
        # We check which one points from the box toward the wall center.
        to_side_wall = np.array(side_wall.center) - np.array(big_box.center)
        if np.dot(N_s, to_side_wall) > 0:
            v_push_side = N_s
        else:
            v_push_side = -N_s

        z_push = 0.02 # Mid-height of the big box to prevent tipping.

    def push_action(r, center, v, z):
        # Move to start position, push, and move back.
        start = center - v * 0.1
        end = center + v * 0.1
        r.move_line(np.r_[start, z], topdown_R(0), T=1.0)
        r.move_line(np.r_[start, z], topdown_R(0), T=0.5)
        r.move_line(np.r_[end, z], topdown_R(0), T=2.0)
        r.move_line(np.r_[start, z], topdown_R(0), T=1.0)

    with step(r, 'push_big_box') as s:
        # Use the TCP as a solid pusher.
        r.open(0.0)
        
        # Push 1: Towards the back wall.
        push_action(r, np.array(big_box.center), v_push_back, z_push)
        
        # Look again to update position.
        sc_u = see(r)
        updated_big = None
        for p in sc_u.all():
            if 0.10 < p.length < 0.14:
                updated_big = p
                break
        
        if updated_big:
            # Push 2: Towards the side wall.
            push_action(r, np.array(updated_big.center), v_push_side, z_push)
        else:
            s.note("Could not find big box after first push")
            
        r.home()

    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Find the big and small boxes in the final look.
        final_parts = sc_final.all()
        if len(final_parts) < 2:
            return s.fail('perception')
        
        sorted_parts = sorted(final_parts, key=lambda p: p.length)
        small_box_f = sorted_parts[0]
        big_box_f = sorted_parts[-1]
        
        # Target: small box on top of the big box.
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

ACTION: TEST
