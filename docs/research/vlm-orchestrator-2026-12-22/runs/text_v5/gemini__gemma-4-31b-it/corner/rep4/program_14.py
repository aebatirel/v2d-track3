from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, flush against both walls,
    and put a small box on top of it.
    The big box is too wide to be picked up, so it must be pushed.
    """

    # --- Step 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The big box and walls can be seen as 'tray' or 'block'.
        # We distinguish them by size and shape.
        small_box = None
        big_box = None
        walls = []

        # Consider all possible kinds for the boxes and walls
        candidates = sc.all()
        
        # Identify the small box: a small block (approx 3-4 cm)
        blocks = sc.all('block')
        if blocks:
            # Smallest block is the small box
            blocks.sort(key=lambda p: p.length)
            small_box = blocks[0]

        # Identify the big box: a larger part, roughly square (10-12 cm)
        # It could be classified as a 'tray' (low, no rim) or 'block'.
        potential_big = [p for p in candidates if p != small_box]
        for p in potential_big:
            # Check if it's roughly square and the right size
            if 0.09 < p.length < 0.14 and 0.09 < p.width < 0.14:
                big_box = p
                break
        
        # Identify the walls: the remaining long parts
        for p in potential_big:
            if p == big_box:
                continue
            # Walls are typically long and thin
            if p.length > 0.15 or p.width > 0.15 or p.kind == 'board':
                walls.append(p)

        if small_box is None or big_box is None:
            return s.fail('perception')

        # Identify back wall vs side wall
        # Back wall: Faces arm base (normal is roughly radial)
        # Side wall: Runs towards base (axis is roughly radial)
        back_wall = None
        side_wall = None
        
        for w in walls:
            rad_v = np.array(w.center) / (np.linalg.norm(w.center) + 1e-6)
            # If axis is perpendicular to radial, it's the back wall
            if abs(np.dot(w.axis, rad_v)) < 0.5:
                back_wall = w
            else:
                side_wall = w

        # If we didn't find them specifically, use the list
        if back_wall is None and len(walls) > 0:
            back_wall = walls[0]
        if side_wall is None and len(walls) > 1:
            side_wall = walls[1]

    # --- Step 2: Push the Big Box into the Corner ---
    with step(r, 'push_big_box') as s:
        # Use the closed gripper as a pusher
        r.open(0.0)
        
        # Define push directions
        # Push direction for back wall: a vector pointing roughly away from base
        # If back_wall is found, use its normal pointing away from the base.
        if back_wall:
            push_dir_back = back_wall.normal if np.dot(back_wall.normal, back_wall.center) > 0 else -back_wall.normal
        else:
            # Fallback: use the radial vector from base to big box
            push_dir_back = np.array(big_box.center) / (np.linalg.norm(big_box.center) + 1e-6)
            
        # Push direction for side wall: perpendicular to back wall
        if side_wall:
            push_dir_side = side_wall.normal if np.dot(side_wall.normal, side_wall.center) > 0 else -side_wall.normal
        else:
            # If side wall not found, we approximate the push as tangential.
            # We try to push in the direction that moves the box toward the expected corner.
            # Given a typical scene, let's assume side wall normal is perpendicular to back wall.
            push_dir_side = np.array([-push_dir_back[1], push_dir_back[0]])

        z_push = 0.02  # Push at 2cm height
        
        def execute_push(direction, box_ref):
            # Start a bit behind the box, push through its center toward the wall
            start_pos = np.array(box_ref.center) - direction * 0.07
            end_pos = np.array(box_ref.center) + direction * 0.10
            
            # Approach
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)
            # Push
            r.move_line(np.r_[end_pos, z_push], topdown_R(0), T=2.0)
            # Retreat
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)

        # Pushing sequence: 
        # 1. Push to back wall.
        execute_push(push_dir_back, big_box)
        
        # Update big box position
        sc_u1 = see(r)
        updated_big = sc_u1.find('block', near=big_box.center, within=0.2) or \
                      sc_u1.find('tray', near=big_box.center, within=0.2)
        if updated_big:
            big_box = updated_big
            # 2. Push to side wall.
            execute_push(push_dir_side, big_box)
            
            # Final update and ensure flush against back wall
            sc_u2 = see(r)
            updated_big_final = sc_u2.find('block', near=big_box.center, within=0.2) or \
                                sc_u2.find('tray', near=big_box.center, within=0.2)
            if updated_big_final:
                big_box = updated_big_final
                execute_push(push_dir_back, big_box)
        
        r.home()

    # --- Step 3: Place Small Box on Top ---
    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Find the boxes in the final scene
        # Small box is the small block; Big box is the larger one
        final_blocks = sc_final.all('block')
        if not final_blocks:
            return s.fail('perception')
        
        final_blocks.sort(key=lambda p: p.length)
        final_small = final_blocks[0]
        
        # Big box might be tray or block
        final_big = sc_final.find('block', near=big_box.center, within=0.2) or \
                    sc_final.find('tray', near=big_box.center, within=0.2)
        
        if final_small is None or final_big is None:
            return s.fail('perception')
        
        # Place small box on top of big box
        dest = place_on(final_big, final_small)
        
        held, why = pick_for(r, final_small, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

