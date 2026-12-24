from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls,
    and put a small box on top of it.
    
    The big box is too wide to be picked up; we use the closed gripper as a pusher.
    """

    # --- Step 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 4: # 2 walls + 2 boxes
            return s.fail('perception')

        # Small box: cube approx 3.0-3.6 cm
        small_box = sc.find('block', within=0.3) # Start with largest, we'll filter
        # Better: find all blocks and pick the smaller one
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort blocks by size (length)
        blocks.sort(key=lambda p: p.length)
        small_box = blocks[0]
        big_box = blocks[-1]

        if big_box.length < 0.10 or small_box.length > 0.05:
            return s.fail('perception')

        # Fence walls are boards
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')

        # The back wall runs roughly square to the arm's reach (axis perp to radial).
        # The side wall runs towards the base (axis parallel to radial).
        back_wall = None
        side_wall = None
        for b in boards:
            # Radial vector from arm base to wall center
            rad_v = np.array(b.center) / (np.linalg.norm(b.center) + 1e-6)
            # Dot product of wall axis and radial vector
            dot_val = abs(np.dot(b.axis, rad_v))
            if dot_val < 0.5: # Axis is roughly perpendicular to radial
                back_wall = b
            else: # Axis is roughly parallel to radial
                side_wall = b
        
        if back_wall is None or side_wall is None:
            # Fallback to just picking the first two boards
            back_wall, side_wall = boards[0], boards[1]

    # --- Step 2: Push the Big Box into the Corner ---
    # We use the closed gripper (TCP) as a pusher.
    with step(r, 'push_big_box') as s:
        r.open(0.0) # Close the gripper to use it as a solid pusher
        
        # Determine the push directions (normals pointing into the fence)
        # For the back wall, the normal that points away from the robot is the one we want.
        push_dir_back = back_wall.normal if np.dot(back_wall.normal, back_wall.center) > 0 else -back_wall.normal
        push_dir_side = side_wall.normal if np.dot(side_wall.normal, side_wall.center) > 0 else -side_wall.normal
        
        z_push = 0.02  # Push at 2cm height (box is 3-3.8cm tall)
        
        def execute_push(direction, reference_box):
            # Start behind the box center, push through the center towards the wall
            start_pos = np.array(reference_box.center) - direction * 0.06
            # End position is well beyond the box's expected final position
            end_pos = np.array(reference_box.center) + direction * 0.12
            
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)
            r.move_line(np.r_[end_pos, z_push], topdown_R(0), T=2.0)
            # Retreat slightly to avoid pulling the box or colliding during the next move
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)

        # Pushing strategy to align and corner the box:
        # 1. Push against the back wall (aligns one side).
        execute_push(push_dir_back, big_box)
        
        # Re-scan to find the new position of the big box
        sc_u1 = see(r)
        updated_big = sc_u1.find('block', near=big_box.center, within=0.15)
        if updated_big:
            big_box = updated_big
            # 2. Push against the side wall (aligns the second side and corners it).
            execute_push(push_dir_side, big_box)
            
            # Re-scan again for final alignment push
            sc_u2 = see(r)
            updated_big_final = sc_u2.find('block', near=big_box.center, within=0.15)
            if updated_big_final:
                big_box = updated_big_final
                # 3. Final push against the back wall to ensure it is flush.
                execute_push(push_dir_back, big_box)
        else:
            s.note("Lost big box after first push")

        r.home()

    # --- Step 3: Place Small Box on Top ---
    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Re-identify parts for accuracy
        final_small = sc_final.find('block', near=small_box.center, within=0.2)
        final_big = sc_final.find('block', near=big_box.center, within=0.2)
        
        if final_small is None or final_big is None:
            return s.fail('perception')
        
        # place_on will center the small box on the top face of the big box.
        dest = place_on(final_big, final_small)
        
        # Pick the small box for that destination
        held, why = pick_for(r, final_small, dest)
        if held is None:
            return s.fail(why)
            
        # Put the small box on the big box
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None
