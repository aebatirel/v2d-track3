from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    
    Strategy:
    1. Identify the big box, small box, and the two fence walls.
    2. Calculate the corner C and the target center P_target.
    3. Push the big box from behind towards the corner to align and seat it.
    4. Look again to find the final positions.
    5. Pick the small box and place it on top of the big box.
    """
    r.home()
    
    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Small and Big boxes are blocks
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort blocks by area to distinguish big and small
        sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width)
        small_box = sorted_blocks[0]
        big_box = sorted_blocks[-1]
        
        # Fence walls are typically boards
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback: try to find them among blocks if the library didn't type them as boards
            # Walls are thin (1cm) and tall (2.5-3cm)
            other_blocks = [b for b in blocks if b != small_box and b != big_box]
            if len(other_blocks) < 2:
                return s.fail('perception')
            # We cast them as boards by assuming they have the board record structure or 
            # we use their box dimensions to simulate the board record.
            # However, according to API, we should use the provided attributes.
            boards = other_blocks
        
        # Identify back wall (roughly perpendicular to arm reach)
        w_back = None
        w_side = None
        for b in boards:
            # Use axis if it's a proper board part, else fallback to box.u
            axis = b.axis if hasattr(b, 'axis') and b.axis is not None else (b.box.u if hasattr(b, 'box') else None)
            if axis is None: continue
            
            center = b.center
            radial = center / np.linalg.norm(center)
            if abs(np.dot(axis, radial)) < 0.21: # Within ~12 degrees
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

    # --- 2. Geometry Calculation ---
    with step(r, 'calculate_target') as s_geom:
        # Find the corner C (the intersection of the two walls)
        axis_back = w_back.axis if hasattr(w_back, 'axis') and w_back.axis is not None else w_back.box.u
        len_back = w_back.length
        ends_back = [w_back.center + (len_back/2)*axis_back, w_back.center - (len_back/2)*axis_back]
        C = min(ends_back, key=lambda p: np.linalg.norm(p - w_side.center))
        
        # Normals pointing from the wall into the interior of the fence (towards the box)
        n_back = w_back.normal * np.sign(np.dot(big_box.center - w_back.center, w_back.normal))
        n_side = w_side.normal * np.sign(np.dot(big_box.center - w_side.center, w_side.normal))
        
        # Target center: Box is square, so target is half-width away from both walls
        w_half = big_box.length / 2.0
        P_target = C + w_half * n_back + w_half * n_side
        s_geom.note(corner=C, target=P_target)

    # --- 3. Push the Big Box ---
    with step(r, 'push_big_box') as s_push:
        # Determine push vector from current center to target center
        b_start = big_box.center
        v_push_full = P_target - b_start
        dist = np.linalg.norm(v_push_full)
        
        if dist < 0.001:
            # Already at target center; nudge it flush
            unit_v = (n_back + n_side) / np.linalg.norm(n_back + n_side)
            p_start = b_start - 0.05 * unit_v
            p_end = P_target + 0.02 * unit_v
        else:
            unit_v = v_push_full / dist
            # Start slightly behind the current center
            p_start = b_start - 0.05 * unit_v
            # End slightly beyond the target to ensure it's flush against the walls
            p_end = P_target + 0.02 * unit_v
            
        # Push at mid-height to avoid tipping the box
        push_z = big_box.top / 2.0
        
        r.open(0.08)
        # Approach point above start
        r.move_line(np.r_[p_start, push_z + 0.05], topdown_R(0), 1.0)
        # Descend to push height
        r.move_line(np.r_[p_start, push_z], topdown_R(0), 0.5)
        # Perform the push
        r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.5)
        # Lift up and home
        r.move_line(np.r_[p_end, push_z + 0.05], topdown_R(0), 1.0)
        r.home()

    # --- 4. Place the Small Box ---
    with step(r, 'stack_small_box') as s_stack:
        # Look again because the big box has moved
        sc_final = see(r)
        blocks_final = sc_final.all('block')
        if len(blocks_final) < 2:
            return s_stack.fail('perception')
            
        # Big box is the largest, Small box is the smallest
        sorted_final = sorted(blocks_final, key=lambda b: b.length * b.width)
        small_box_final = sorted_final[0]
        big_box_final = sorted_final[-1]
        
        # Goal: Place small box on top of the big box
        dest = place_on(big_box_final, small_box_final)
        
        # Pick small box for the placement
        held, why = pick_for(r, small_box_final, dest)
        if held is None:
            return s_stack.fail(why)
            
        # Put small box on top
        why = put(r, held, dest)
        if why:
            return s_stack.fail(why)

    return None

