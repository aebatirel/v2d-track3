from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    
    Strategy:
    1. Identify the big box, the fence, and the small box using see(r).
    2. Use the fence's geometry to locate the corner C.
    3. Push the big box from its current position toward and slightly past the corner.
    4. Once the big box is in place, pick the small box and place it on top.
    """
    r.home()
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # All potential parts
        trays = sc.all('tray')
        blocks = sc.all('block')
        
        # The small box is the smallest block
        small_box = None
        if blocks:
            small_box = min(blocks, key=lambda b: b.length * b.width)
        
        if small_box is None:
            return s.fail('perception')

        # Both the big box and the fence are likely seen as 'tray' (low, long, no rim).
        # The fence (L-shaped) will have a larger bounding box/area than the big box.
        big_box = None
        fence = None
        
        if len(trays) >= 2:
            sorted_trays = sorted(trays, key=lambda t: t.length * t.width)
            big_box = sorted_trays[0]
            fence = sorted_trays[-1]
        elif len(trays) == 1:
            # If only one tray, look for the big box as a block
            big_box = trays[0]
            other_blocks = [b for b in blocks if b != small_box]
            if other_blocks:
                fence = max(other_blocks, key=lambda b: b.length * b.width)
        
        if big_box is None or fence is None:
            return s.fail('perception')
            
    # 2. Locate the Corner C
    # The back wall (long side of the fence) is along fence.axis.
    # The side wall runs from one end of the back wall towards the base.
    # Therefore, the corner C is the end of the back wall farthest from the base.
    with step(r, 'find_corner') as s_c:
        # Calculate the end of the axis furthest from the robot base
        C = fence.center + np.sign(np.dot(fence.center, fence.axis)) * (fence.length / 2) * fence.axis
        s_c.note(corner=C)

    # 3. Pushing the Big Box
    with step(r, 'push_big_box') as s1:
        b_start = big_box.center
        diff = C - b_start
        dist = np.linalg.norm(diff)
        
        if dist < 0.001:
            # Box is already at the corner; just nudge it
            v_push = fence.axis
        else:
            v_push = diff / dist
            
        # Push height: mid-height of the big box to avoid tipping
        push_z = big_box.top / 2.0
        
        # Start slightly behind the box and push slightly past the corner to ensure it's flush.
        p_start = b_start - 0.05 * v_push
        p_end = C + 0.05 * v_push
        
        r.open(0.08) 
        
        # Approach and Lower
        r.move_line(np.r_[p_start, push_z + 0.05], topdown_R(0), 1.0)
        r.move_line(np.r_[p_start, push_z], topdown_R(0), 0.5)
        # Execute the push
        r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
        # Lift and home
        r.move_line(np.r_[p_end, push_z + 0.05], topdown_R(0), 1.0)
        r.home()

    # 4. Placing the Small Box
    with step(r, 'stack_small_box') as s2:
        # Refresh scene to find the big box's new position
        sc_final = see(r)
        
        # The big box is now near the corner C
        trays_final = sc_final.all('tray')
        if not trays_final:
            return s2.fail('perception')
        
        # Identify the big box (the tray nearest the corner C that isn't the fence)
        # We compare by distance to C and approximate size
        candidates = [t for t in trays_final if abs(t.length - big_box.length) < 0.05]
        if not candidates:
            candidates = trays_final
        
        base = min(candidates, key=lambda t: np.linalg.norm(t.center - C))
        
        # Identify the small box
        small = sc_final.find('block')
        if small is None:
            return s2.fail('perception')
        
        # Goal: Place small box on top of big box
        dest = place_on(base, small)
        
        # Pick and Place
        held, why = pick_for(r, small, dest)
        if held is None:
            return s2.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s2.fail(why)

    return None

ACTION: TEST
