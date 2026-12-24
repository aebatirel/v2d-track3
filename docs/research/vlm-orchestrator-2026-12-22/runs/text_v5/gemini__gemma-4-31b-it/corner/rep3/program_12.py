from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    then place a small box on top of it.
    
    Strategy:
    1. Perceive the big box, the fence (L-shape), and the small box.
    2. Identify the big box and fence among 'tray' or 'block' parts.
    3. Push the big box toward the center of the fence's inside area, 
       shoving it slightly past the center to ensure it hits both walls.
    4. Re-perceive the big box's new position.
    5. Place the small box on top of the big box.
    """
    r.home()
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify all candidate parts
        trays = sc.all('tray')
        blocks = sc.all('block')
        
        # The small box is the smallest block
        small_box = None
        if blocks:
            small_box = min(blocks, key=lambda b: b.length * b.width)
        
        if small_box is None:
            return s.fail('perception')

        # Identify the big box and the fence.
        # Based on logs, both the big box and the fence are often seen as 'tray'.
        # The big box is roughly 11x11 cm, the fence is L-shaped (~19x9 cm).
        # The big box is the smaller of the trays.
        big_box = None
        fence = None
        
        if len(trays) >= 2:
            # Sort trays by area
            sorted_trays = sorted(trays, key=lambda t: t.length * t.width)
            big_box = sorted_trays[0]
            fence = sorted_trays[-1]
        elif len(trays) == 1:
            # If only one tray, it's likely the big box, and the fence is a block
            big_box = trays[0]
            # The fence would be the largest remaining block
            other_blocks = [b for b in blocks if b != small_box]
            if other_blocks:
                fence = max(other_blocks, key=lambda b: b.length * b.width)
        
        if big_box is None or fence is None:
            return s.fail('perception')
            
        # The fence is likely a tray with an 'inside' record.
        # We use the center of the fence's inside as the target for the push.
        if fence.kind == 'tray':
            target_xy = fence.inside.center
        else:
            # Fallback to the fence's general center
            target_xy = fence.center

    # 2. Pushing the Big Box
    # We push the big box from its current position toward the fence target.
    with step(r, 'push_big_box') as s1:
        b_start = big_box.center
        diff = target_xy - b_start
        dist = np.linalg.norm(diff)
        if dist < 0.01:
            # Already very close, just a small nudge
            v_push = np.r_[1, 0]
        else:
            v_push = diff / dist
            
        # Push height: mid-height of the big box to prevent tipping
        push_z = big_box.top / 2.0
        
        # Start slightly behind the box and push past the target to ensure it's flush.
        # The big box is ~12cm wide, so we start 5cm back and push 5cm past target.
        p_start = b_start - 0.05 * v_push
        p_end = target_xy + 0.05 * v_push
        
        r.open(0.08) # Ensure jaws are open
        
        # Approach
        r.move_line(np.r_[p_start, push_z + 0.05], topdown_R(0), 1.0)
        # Lower to push height
        r.move_line(np.r_[p_start, push_z], topdown_R(0), 0.5)
        # Push
        r.move_line(np.r_[p_end, push_z], topdown_R(0), 2.0)
        # Lift and home
        r.move_line(np.r_[p_end, push_z + 0.05], topdown_R(0), 1.0)
        r.home()

    # 3. Placing the Small Box
    with step(r, 'stack_small_box') as s2:
        # Look again to find the big box in its new position
        sc_final = see(r)
        
        # Find the big box (tray) nearest to the fence target
        trays_final = sc_final.all('tray')
        if not trays_final:
            return s2.fail('perception')
        
        # The big box is the one closest to the fence target that isn't the fence itself
        # To be safe, just find the tray nearest the target that is approximately big-box sized
        candidates = [t for t in trays_final if abs(t.length - big_box.length) < 0.05]
        if not candidates:
            candidates = trays_final
        
        base = min(candidates, key=lambda t: np.linalg.norm(t.center - target_xy))
        
        # Find the small box (the block)
        small = sc_final.find('block')
        if small is None:
            return s2.fail('perception')
        
        # Plan placement on top of the big box.
        # place_on(base, part) centres the part on the base.
        dest = place_on(base, small)
        
        # Pick the small box for this destination
        held, why = pick_for(r, small, dest)
        if held is None:
            return s2.fail(why)
        
        # Place the small box on the big box
        why = put(r, held, dest)
        if why:
            return s2.fail(why)

    return None

ACTION: TEST
