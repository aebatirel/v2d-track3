from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to be picked up, so it must be pushed using the TCP.
    """

    # --- Step 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')

        # Identify the small box (approx 3-3.6 cm)
        small_box = None
        for p in all_parts:
            if p.length < 0.05:
                small_box = p
                break
        
        # Identify the big box (approx 10.5-12 cm)
        big_box = None
        for p in all_parts:
            if p != small_box and 0.10 < p.length < 0.13:
                big_box = p
                break
        
        if small_box is None or big_box is None:
            return s.fail('perception')
        
        # Identify the fence walls (boards)
        walls = [p for p in all_parts if p != small_box and p != big_box]
        if len(walls) < 2:
            return s.fail('perception')
        
        # The back wall faces the arm's base (normal is roughly radial).
        # The side wall runs towards the base (axis is roughly radial).
        back_wall = None
        side_wall = None
        for w in walls:
            rad_v = np.array(w.center) / (np.linalg.norm(w.center) + 1e-6)
            if abs(np.dot(w.axis, rad_v)) < 0.4: # axis is perpendicular to radial
                back_wall = w
            else:
                side_wall = w
        
        if back_wall is None or side_wall is None:
            # Fallback to first two boards found
            back_wall, side_wall = walls[0], walls[1]

    # --- Step 2: Push the Big Box into the Corner ---
    # We use the closed gripper as a pusher.
    # Strategy: Push against the back wall, then the side wall, then the back wall again.
    with step(r, 'push_big_box') as s:
        r.open(0.0)
        
        # Determine push directions (from box center towards wall center)
        # Vector from big box to back wall
        v_to_back = np.array(back_wall.center) - np.array(big_box.center)
        push_dir_back = v_to_back / (np.linalg.norm(v_to_back) + 1e-6)
        
        # Vector from big box to side wall
        v_to_side = np.array(side_wall.center) - np.array(big_box.center)
        push_dir_side = v_to_side / (np.linalg.norm(v_to_side) + 1e-6)
        
        z_push = 0.02  # Push at 2cm height to avoid tipping (box is ~3.5cm)
        
        def do_push(dir_vec):
            # Start behind the box center, push through the center to the wall
            start_pos = np.array(big_box.center) - dir_vec * 0.06
            end_pos = np.array(big_box.center) + dir_vec * 0.08
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[end_pos, z_push], topdown_R(0), T=2.0)
            # Pull back slightly to avoid dragging the box out of place
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)

        # Sequence of pushes to align and corner the box
        do_push(push_dir_back)
        
        # Update perception for the second push
        sc_u = see(r)
        updated_big = sc_u.find('block', near=big_box.center, within=0.1)
        if updated_big:
            big_box = updated_big
            v_to_side = np.array(side_wall.center) - np.array(big_box.center)
            push_dir_side = v_to_side / (np.linalg.norm(v_to_side) + 1e-6)
            do_push(push_dir_side)
            
            # Final push to ensure it's flush against back wall
            v_to_back = np.array(back_wall.center) - np.array(big_box.center)
            push_dir_back = v_to_back / (np.linalg.norm(v_to_back) + 1e-6)
            do_push(push_dir_back)
        else:
            s.note("lost big box after first push")

        r.home()

    # --- Step 3: Place Small Box on Top ---
    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Re-identify parts
        final_small = sc_final.find('block', near=small_box.center, within=0.1)
        final_big = sc_final.find('block', near=big_box.center, within=0.1)
        
        if final_small is None or final_big is None:
            return s.fail('perception')
        
        # Target: small box on top of the big box.
        # place_on will center the small box on the top face of the big box.
        dest = place_on(final_big, final_small)
        
        # Pick the small box
        held, why = pick_for(r, final_small, dest)
        if held is None:
            return s.fail(why)
            
        # Place the small box on top
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

ACTION: TEST
