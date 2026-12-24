from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence and place a small box on top.
    
    Strategy:
    1. Identify the big box (BB), small box (SB), and the fence.
    2. Use the fence's geometry to find the inner corner C.
    3. Calculate the target position for BB to be flush in the corner.
    4. Push the BB into the corner using the closed gripper at a safe height.
    5. Re-scan for the final BB position and place the SB on top.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Identify parts by size and kind
        # BB is roughly 11cm square. It might be seen as a 'tray' or 'block'.
        bb = None
        for p in all_parts:
            if (p.kind == 'tray' or p.kind == 'block') and 0.09 < (p.length if p.length else 0) < 0.14:
                if abs((p.length if p.length else 0) - (p.width if p.width else 0)) < 0.04:
                    bb = p
                    break
        
        # Fence is the largest object, typically a 'tray' with the longest length.
        fence = None
        for p in all_parts:
            if p is not bb and (p.length if p.length else 0) > 0.15:
                fence = p
                break
        
        # SB is the smallest 'block'.
        sb = None
        for p in all_parts:
            if p is not bb and p is not fence:
                if sb is None or (p.length if p.length else 0) < (sb.length if sb.length else 1.0):
                    sb = p
                    
        if bb is None or sb is None or fence is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Fence is an L-shape. The long axis is the back wall.
        # The corner C is one of the ends of the long axis.
        # The side wall runs from C towards the arm's base.
        axis = np.array(fence.axis)
        E1 = np.array(fence.center) + (fence.length / 2) * axis
        E2 = np.array(fence.center) - (fence.length / 2) * axis
        
        # The corner C is the end such that the vector from C to the base is
        # roughly perpendicular to the back wall axis.
        def is_corner(E):
            d_side = -E / np.linalg.norm(E) if np.linalg.norm(E) > 1e-3 else np.zeros(2)
            return abs(np.dot(d_side, axis))
        
        C = E1 if is_corner(E1) < is_corner(E2) else E2
        
        # Define normals pointing from the walls into the room.
        # n_back is perpendicular to 'axis', n_side is perpendicular to d_side.
        d_side = -C / np.linalg.norm(C) if np.linalg.norm(C) > 1e-3 else np.zeros(2)
        
        # Disambiguate normals using the BB's current position.
        B_curr = np.array(bb.center)
        
        # Projection of (B_curr - C) onto the plane perpendicular to the wall.
        vec_to_bb = B_curr - C
        n_back = vec_to_bb - np.dot(vec_to_bb, axis) * axis
        n_back /= np.linalg.norm(n_back)
        
        n_side = vec_to_bb - np.dot(vec_to_bb, d_side) * d_side
        n_side /= np.linalg.norm(n_side)
        
        # BB target: flush against both walls. 
        # Wall thickness is ~1cm; reference point is center of the box.
        L = bb.length if bb.length else 0.11
        # Offset from C is half-width of box + small gap/wall adjustment.
        B_target = C + (L / 2 + 0.005) * n_back + (L / 2 + 0.005) * n_side
        
    with step(r, 'push_box') as s:
        # Use closed gripper as a pusher.
        # Push direction is from B_curr to B_target.
        diff = B_target - np.array(bb.center)
        dist = np.linalg.norm(diff)
        if dist < 1e-4:
            # Already there, just skip to stacking
            r.home()
        else:
            u = diff / dist
            # Pushing height should be low to avoid tipping (BB height is 3-4cm).
            push_z = 0.015
            
            # Start behind the BB and push to just behind the target.
            margin = 0.06
            p_start_xy = np.array(bb.center) - margin * u
            p_end_xy = B_target - (margin - 0.02) * u
            
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0) # Close gripper to use as a flat pusher
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.0)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Scan again to find the final BB position for precise stacking.
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Identify BB (largest square-ish part)
        bb_final = None
        for p in all_parts2:
            if (p.kind == 'tray' or p.kind == 'block') and 0.09 < (p.length if p.length else 0) < 0.14:
                bb_final = p
                break
        if bb_final is None:
            # Fallback to the widest part that isn't the SB
            bb_final = max(all_parts2, key=lambda p: p.width if p.width else 0)
            
        # Identify SB (smallest block)
        sb_final = None
        for p in all_parts2:
            if p is not bb_final:
                if sb_final is None or (p.length if p.length else 0) < (sb_final.length if sb_final.length else 1.0):
                    sb_final = p
        
        if bb_final is None or sb_final is None:
            return s.fail('perception')
            
        # Stack SB on BB.
        dest = place_on(bb_final, sb_final)
        
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

