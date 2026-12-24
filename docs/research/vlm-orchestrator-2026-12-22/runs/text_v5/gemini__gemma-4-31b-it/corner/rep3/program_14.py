from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    
    Strategy:
    1. Identify the big box, small box, and fence walls.
    2. Locate the corner C of the fence.
    3. Push the big box towards the corner until it is flush.
    4. Place the small box on top of the big box.
    """
    r.home()
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The big and small boxes are blocks.
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Small box is the smallest; big box is the largest block.
        small_box = min(blocks, key=lambda b: b.length * b.width)
        big_box = max(blocks, key=lambda b: b.length * b.width)
        
        # Fence walls are boards (thin, standing on edge).
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback: check if walls are blocks (though dimensions suggest boards).
            # If they are blocks, they would be the ones with very small width.
            other_blocks = [b for b in blocks if b != small_box and b != big_box]
            if len(other_blocks) < 2:
                return s.fail('perception')
            # Treat these as boards for the logic below
            # We'll need to manually set axis/normal.
            boards = other_blocks
        
        # Identify which board is the back wall (roughly perpendicular to robot radial vector).
        # The back wall faces the arm's base within 12 degrees.
        def is_back_wall(b):
            # b.axis is the long side. Back wall axis is perpendicular to radial.
            center = b.center
            radial = center / np.linalg.norm(center)
            axis = b.axis if hasattr(b, 'axis') else np.array([0,0]) # Basic safety
            return abs(np.dot(axis, radial)) < 0.21 # approx 12 degrees
            
        # Find back wall and side wall
        w_back = None
        w_side = None
        for b in boards:
            if is_back_wall(b):
                w_back = b
                break
        
        if w_back is None:
            w_back = boards[0]
        
        for b in boards:
            if b != w_back:
                w_side = b
                break
                
        if w_back is None or w_side is None:
            return s.fail('perception')

    # 2. Locate the Corner C and Target Center
    with step(r, 'locate_corner') as s_c:
        # The corner C is the end of the back wall closest to the side wall.
        # A board has axis and length.
        axis_back = w_back.axis
        len_back = w_back.length
        ends_back = [w_back.center + (len_back/2)*axis_back, w_back.center - (len_back/2)*axis_back]
        C = min(ends_back, key=lambda p: np.linalg.norm(p - w_side.center))
        
        # Normals pointing away from the walls into the box area.
        # Use sign to ensure normals point toward the current big box position.
        n_back = w_back.normal * np.sign(np.dot(big_box.center - w_back.center, w_back.normal))
        n_side = w_side.normal * np.sign(np.dot(big_box.center - w_side.center, w_side.normal))
        
        # Target center for the big box (assuming width ~ 11cm).
        w = big_box.length / 2.0
        P_target = C + w * n_back + w * n_side
        s_c.note(corner=C, target=P_target)

    # 3. Pushing the Big Box
    with step(r, 'push_big_box') as s_push:
        # Push from current center to target center.
        b_start = big_box.center
        v_push = P_target - b_start
        dist = np.linalg.norm(v_push)
        if dist < 0.001:
            # Already there, just nudge to be sure.
            v_push = n_back + n_side
            dist = 0.05
        else:
            v_push = v_push / dist
            
        # Mid-height push to prevent tipping.
        push_z = big_box.top / 2.0
        
        # Start behind the box and push slightly past the target.
        p_start = b_start - 0.06 * v_push
        p_end = P_target + 0.06 * v_push
        
        r.open(0.08)
        # Approach
        r.move_line(np.r_[p_start, push_z + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start, push_z], topdown_R(0), 0.5)
        # Push
        r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
        # Lift
        r.move_line(np.r_[p_end, push_z + 0.05], topdown_R(0), 1.0)
        r.home()

    # 4. Placing the Small Box
    with step(r, 'stack_small_box') as s_stack:
        # Look again to find the updated position of the big box.
        sc_final = see(r)
        blocks_final = sc_final.all('block')
        if not blocks_final:
            return s_stack.fail('perception')
            
        # The big box is now the largest block near the corner.
        big_box_final = max(blocks_final, key=lambda b: b.length * b.width)
        small_box_final = min(blocks_final, key=lambda b: b.length * b.width)
        
        if big_box_final is None or small_box_final is None:
            return s_stack.fail('perception')
            
        # Goal: Place small box on top of big box.
        dest = place_on(big_box_final, small_box_final)
        
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)

    return None

ACTION: TEST

