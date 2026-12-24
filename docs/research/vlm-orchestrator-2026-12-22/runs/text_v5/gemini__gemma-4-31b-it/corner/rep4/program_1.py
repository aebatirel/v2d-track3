from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    The big box is too wide to pick up, so it must be pushed.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # The big box is the largest block.
        all_blocks = sc.all('block')
        if len(all_blocks) < 2:
            return s.fail('perception')
        
        # Sort blocks by their size to distinguish big and small.
        # blocks.length is the largest dimension.
        sorted_blocks = sorted(all_blocks, key=lambda b: b.length, reverse=True)
        big_box = sorted_blocks[0]
        small_box = sorted_blocks[1]
        
        # Fence walls are seen as boards.
        boards = sc.all('board')
        if len(boards) < 2:
            # If not seen as boards, they might be blocks. This is a fallback.
            # But based on dimensions (1cm thick, 3cm tall), they should be boards.
            return s.fail('perception')
        
        # Identify back wall and side wall.
        # Back wall faces the base within 12 degrees.
        # Its normal is roughly parallel to the radial vector from the base.
        back_wall = None
        side_wall = None
        for b in boards:
            radial = np.array([b.center[0], b.center[1]])
            radial /= np.linalg.norm(radial)
            dot = abs(np.dot(b.board.normal, radial))
            if dot > 0.9: # cos(25 deg) approx 0.9. 12 deg is tighter.
                back_wall = b
                break
        
        if back_wall is None:
            # Fallback: just pick the one with the normal closest to the base axis.
            back_wall = boards[0]
            
        side_wall = boards[1] if back_wall == boards[0] else boards[0]

    # Calculate the target center of the big box.
    # P_goal = Corner + (S/2)*n_back + (S/2)*n_side
    # n_back and n_side must point INTO the corner area.
    S = big_box.length
    n_back = back_wall.board.normal
    n_side = side_wall.board.normal
    
    # Ensure normals point towards the big box's current position.
    if np.dot(n_back, np.array(big_box.center) - np.array(back_wall.board.center)) < 0:
        n_back = -n_back
    if np.dot(n_side, np.array(big_box.center) - np.array(side_wall.board.center)) < 0:
        n_side = -n_side
        
    # The corner is where the two walls meet.
    # It's one of the endpoints of the back wall.
    endpoint1 = np.array(back_wall.board.center) + (back_wall.board.length/2) * np.array(back_wall.board.axis)
    endpoint2 = np.array(back_wall.board.center) - (back_wall.board.length/2) * np.array(back_wall.board.axis)
    dist1 = np.linalg.norm(endpoint1 - np.array(side_wall.board.center))
    dist2 = np.linalg.norm(endpoint2 - np.array(side_wall.board.center))
    corner = endpoint1 if dist1 < dist2 else endpoint2
    
    # Goal center for the big box.
    # Reference point of a block is its center.
    p_goal = corner + (S/2) * n_back + (S/2) * n_side
    z_push = big_box.top / 2  # Push at mid-height to avoid tipping.

    with step(r, 'push_big_box') as s:
        r.open(0.0) # Close gripper to push with the pads/TCP.
        
        # 1. Push against the back wall.
        # Position TCP at the far side of the box along the back wall normal.
        curr_center = np.array(big_box.center)
        push_start_1 = curr_center + (S/2) * n_back
        push_end_1 = p_goal + (S/2) * n_back
        
        # Move to push position.
        r.move_line(np.r_[push_start_1, z_push], topdown_R(0), T=1.0)
        # Push linearly to the goal's alignment with the back wall.
        r.move_line(np.r_[push_end_1, z_push], topdown_R(0), T=2.0)
        
        # 2. Push against the side wall.
        # Need a new look to update the big box center after the first push.
        sc_after_1 = see(r)
        big_box_updated = sc_after_1.get(big_box)
        if big_box_updated is None:
            # Try to find it near the goal.
            big_box_updated = sc_after_1.find('block', near=p_goal)
        
        if big_box_updated is None:
            return s.fail('perception')
        
        curr_center_2 = np.array(big_box_updated.center)
        push_start_2 = curr_center_2 + (S/2) * n_side
        push_end_2 = p_goal + (S/2) * n_side
        
        # Move to push position.
        r.move_line(np.r_[push_start_2, z_push], topdown_R(0), T=1.0)
        # Push linearly to the goal.
        r.move_line(np.r_[push_end_2, z_push], topdown_R(0), T=2.0)
        
        r.home()

    with step(r, 'place_small_box') as s:
        # Look again to get final positions.
        sc_final = see(r)
        big_box_final = sc_final.get(big_box)
        if big_box_final is None:
            big_box_final = sc_final.find('block', near=p_goal)
        
        small_box_final = sc_final.find('block', exclude=(big_box_final if big_box_final else big_box))
        
        if big_box_final is None or small_box_final is None:
            return s.fail('perception')
        
        # Place small box on top of big box.
        # place_on uses the center and top of the base part.
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s.fail(why)
            
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    return None

