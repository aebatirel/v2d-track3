from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    """

    # --- Step 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the small box: smallest block (approx 3-4 cm)
        blocks = sc.all('block')
        small_box = None
        if blocks:
            blocks.sort(key=lambda p: p.length)
            small_box = blocks[0]

        # Identify the big box: roughly square (10-12 cm), could be 'tray' or 'block'
        big_box = None
        candidates = sc.all()
        for p in candidates:
            if p == small_box:
                continue
            if 0.09 < p.length < 0.14 and 0.09 < p.width < 0.14:
                big_box = p
                break
        
        if small_box is None or big_box is None:
            return s.fail('perception')

        # Identify walls: the remaining parts
        walls = [p for p in candidates if p != small_box and p != big_box]
        if not walls:
            return s.fail('perception')

        # Distinguish back wall vs side wall
        # Back wall: axis is roughly perpendicular to the radial vector from the base
        # Side wall: axis is roughly parallel to the radial vector
        back_wall = None
        side_wall = None
        
        def get_back_score(w):
            rad = np.array(w.center) / (np.linalg.norm(w.center) + 1e-6)
            return 1.0 - abs(np.dot(w.axis, rad)) # Higher if axis is perpendicular to radial

        walls.sort(key=get_back_score, reverse=True)
        back_wall = walls[0]
        side_wall = walls[1] if len(walls) > 1 else walls[0]

    # --- Step 2: Push the Big Box into the Corner ---
    with step(r, 'push_big_box') as s:
        r.open(0.0) # Use closed gripper as pusher
        
        # Calculate push directions based on wall geometry
        # dir_back: perpendicular to back wall, pointing towards it
        dir_back = back_wall.normal * np.sign(np.dot(back_wall.normal, 
                                                    np.array(back_wall.center) - np.array(big_box.center)))
        
        # dir_side: parallel to back wall, pointing towards the side wall
        # The side wall is at one end of the back wall.
        dir_side = back_wall.axis * np.sign(np.dot(back_wall.axis, 
                                                   np.array(side_wall.center) - np.array(big_box.center)))
        
        z_push = 0.02 # Push at 2cm height (box is 3-3.8cm tall)
        
        def execute_push(direction, current_box):
            # Pushing logic: start slightly behind, push a distance that ensures contact
            start_pos = np.array(current_box.center) - direction * 0.06
            end_pos = np.array(current_box.center) + direction * 0.12
            
            # Move to start
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)
            # Push
            r.move_line(np.r_[end_pos, z_push], topdown_R(0), T=2.0)
            # Retreat
            r.move_line(np.r_[start_pos, z_push], topdown_R(0), T=1.0)

        # Sequence to corner the box: 
        # 1. Push against back wall.
        execute_push(dir_back, big_box)
        
        # Re-see to update position before next push
        sc_u1 = see(r)
        updated_big = sc_u1.find('block', near=big_box.center, within=0.2) or \
                      sc_u1.find('tray', near=big_box.center, within=0.2)
        if updated_big:
            big_box = updated_big
            # 2. Slide along back wall into the side wall.
            execute_push(dir_side, big_box)
            
            # Final re-see and push to ensure it's flush against back wall.
            sc_u2 = see(r)
            updated_big_final = sc_u2.find('block', near=big_box.center, within=0.2) or \
                                sc_u2.find('tray', near=big_box.center, within=0.2)
            if updated_big_final:
                big_box = updated_big_final
                execute_push(dir_back, big_box)
        
        r.home()

    # --- Step 3: Place Small Box on Top ---
    with step(r, 'place_small_box') as s:
        sc_final = see(r)
        # Find the boxes again
        final_blocks = sc_final.all('block')
        if not final_blocks:
            return s.fail('perception')
        
        # Small box is the smallest block
        final_blocks.sort(key=lambda p: p.length)
        final_small = final_blocks[0]
        
        # Big box is the larger one near the target area
        final_big = sc_final.find('block', near=big_box.center, within=0.2) or \
                    sc_final.find('tray', near=big_box.center, within=0.2)
        
        if final_small is None or final_big is None:
            return s.fail('perception')
        
        # Plan the placement on top of the big box
        dest = place_on(final_big, final_small)
        
        held, why = pick_for(r, final_small, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None
