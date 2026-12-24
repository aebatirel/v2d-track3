from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Identify BB, SB, and the L-shaped fence using size and shape.
    2. Determine the fence's outer corner (the vertex of the L) and the directions into the room.
    3. Calculate the target center for the BB to be flush against both walls.
    4. Push the BB diagonally from its current position into the corner to align and seat it.
    5. Re-scan the scene to find the final BB position and place the SB on top.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Big box (BB) is roughly 11cm square.
        bb = None
        for p in all_parts:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            # BB is around 10.5-12 cm.
            if 0.09 < l < 0.14 and abs(l - w) < 0.04:
                bb = p
                break
        
        # Small box (SB) is a cube around 3.0-3.6 cm.
        sb = None
        for p in all_parts:
            if p is bb: continue
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if 0.02 < l < 0.05 and abs(l - w) < 0.02:
                sb = p
                break
        
        # Fence is the largest part remaining.
        fence = None
        for p in all_parts:
            if p is not bb and p is not sb:
                fence = p
                break
        
        if bb is None or sb is None or fence is None:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Calculate bounding box of the fence to find the outer corner.
        P_fence = np.array(fence.P)
        x_min, y_min = np.min(P_fence[:, 0]), np.min(P_fence[:, 1])
        x_max, y_max = np.max(P_fence[:, 0]), np.max(P_fence[:, 1])
        
        B_curr = np.array(bb.center)
        L = bb.length if bb.length else 0.11
        
        # Candidate outer corners of the bounding box.
        # For each, define the normals pointing into the box.
        candidates = [
            (np.array([x_min, y_min]), np.array([1, 0]), np.array([0, 1])),
            (np.array([x_max, y_min]), np.array([-1, 0]), np.array([0, 1])),
            (np.array([x_max, y_max]), np.array([-1, 0]), np.array([0, -1])),
            (np.array([x_min, y_max]), np.array([1, 0]), np.array([0, -1])),
        ]
        
        P_outer = None
        n_back, n_side = None, None
        
        # The outer corner is the one such that the BB is in the quadrant it opens into.
        for p_i, n1, n2 in candidates:
            if np.dot(B_curr - p_i, n1) > 0 and np.dot(B_curr - p_i, n2) > 0:
                P_outer = p_i
                n_back, n_side = n1, n2
                break
        
        if P_outer is None:
            return s.fail('perception')

        # Target BB center: flush against walls. 
        # Walls are 1cm thick. Target = P_outer + (L/2 + thickness)*n_back + (L/2 + thickness)*n_side.
        # We add a small offset for the wall thickness.
        thickness = 0.01
        B_target = P_outer + (L/2 + thickness) * n_back + (L/2 + thickness) * n_side
        
    with step(r, 'push_box') as s:
        B_curr_arr = np.array(bb.center)
        diff = B_target - B_curr_arr
        dist = np.linalg.norm(diff)
        
        if dist < 0.01:
            # Already in place.
            r.home()
        else:
            u = diff / dist
            # BB height is 3.0-3.8 cm. Push at 1.8 cm to keep it stable.
            push_z = 0.018
            
            # Position gripper behind the BB.
            margin = 0.06
            p_start_xy = B_curr_arr - margin * u
            # Push slightly beyond the target to ensure it hits the corner.
            p_end_xy = B_target + 0.015 * u
            
            r.open(0.08)
            r.move_line([p_start_xy[0], p_start_xy[1], push_z], topdown_R(0), 1.0)
            r.open(0.0) # Close jaws to use as a pusher.
            r.move_line([p_end_xy[0], p_end_xy[1], push_z], topdown_R(0), 2.5)
            r.open(0.08)
            r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to find the updated BB position and the SB.
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Identify BB (largest square-ish) and SB (smallest block).
        bb_final = None
        for p in all_parts2:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if 0.09 < l < 0.15 and abs(l - w) < 0.04:
                bb_final = p
                break
        if bb_final is None:
            # Fallback: largest part that isn't a wall.
            bb_final = max(all_parts2, key=lambda p: (p.length if p.length else 0))
            
        sb_final = None
        for p in all_parts2:
            if p is bb_final: continue
            l = p.length if p.length else 0
            if 0.02 < l < 0.05:
                sb_final = p
                break
        
        if bb_final is None or sb_final is None:
            return s.fail('perception')
            
        # Stack the SB on top of the BB.
        # place_on defaults to the center of the base.
        dest = place_on(bb_final, sb_final)
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

ACTION: TEST
