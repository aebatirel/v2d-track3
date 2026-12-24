from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Perception: Identify BB, SB, and the Fence.
    2. Geometry: Find the L-shaped corner (back wall and side wall).
    3. Push Sequence:
       - Push BB in +x direction to hit the back wall.
       - Push BB in ±y direction to hit the side wall.
       - Push BB in +x direction again to ensure it is flush against both.
    4. Placement: Re-scan, then pick SB and place it on top of the now-cornered BB.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        
        # BB: Large square (~11cm). Likely identified as 'tray' or 'block'.
        bb = None
        for p in all_parts:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if 0.09 < l < 0.14 and 0.09 < w < 0.14:
                bb = p
                break
        
        # SB: Small cube (~3cm). Identified as 'block'.
        sb = None
        for p in all_parts:
            if p.kind == 'block':
                l = p.length if p.length else 0
                if 0.02 < l < 0.06:
                    sb = p
                    break
        
        # Fence: Other parts.
        fence_parts = [p for p in all_parts if p is not bb and p is not sb]
        
        if bb is None or sb is None or not fence_parts:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Combine all fence points to find the L-corner
        P_F = np.concatenate([np.array(p.P) for p in fence_parts])
        
        # Back wall: Max X extent (faces arm's base within 12 deg)
        x_back = np.max(P_F[:, 0])
        
        # Side wall: Points not on the back wall
        P_side = P_F[P_F[:, 0] < x_back - 0.02]
        if len(P_side) < 10:
            return s.fail('perception')
            
        y_side = np.median(P_side[:, 1])
        
        # Side wall direction relative to BB: 1 if side wall is at higher Y, -1 if lower.
        side_dir = 1 if y_side > bb.center[1] else -1
        
        # BB dimensions (half-width)
        L_half = (bb.length if bb.length else 0.11) / 2.0
        t = 0.01 # wall thickness
        
        # Target center: flush against walls
        x_target = x_back - t - L_half
        y_target = y_side - side_dir * (t + L_half)
        
        B_target = np.array([x_target, y_target])
        B_curr = np.array(bb.center)

    with step(r, 'push_box') as s:
        # Push height: Very low to prevent tipping (BB is 3.0-3.8 cm tall)
        push_z = 0.012 
        
        # Closed gripper acts as a plunger
        r.open(0.0) 
        
        # Phase 1: Push BB against back wall (+x direction)
        # Approach from behind the box
        approach_x = B_curr[0] - 0.05
        r.move_line([approach_x, B_curr[1], push_z], topdown_R(0), 1.0)
        # Push past the target X
        r.move_line([x_target + 0.02, B_curr[1], push_z], topdown_R(0), 2.0)
        
        # Phase 2: Push BB against side wall (±y direction)
        # Approach from the opposite side of the side wall
        approach_y = y_target - side_dir * (L_half + 0.05)
        r.move_line([x_target, approach_y, push_z], topdown_R(0), 1.0)
        # Push past the target Y
        r.move_line([x_target, y_target + side_dir * 0.02, push_z], topdown_R(0), 2.0)
        
        # Phase 3: Final push into corner to ensure it's flush
        r.move_line([x_target - 0.03, y_target, push_z], topdown_R(0), 1.0)
        r.move_line([x_target + 0.01, y_target, push_z], topdown_R(0), 1.5)
        
        r.open(0.08)
        r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan for final positions
        sc2 = see(r)
        all_parts2 = sc2.all()
        
        # Find the BB (the one now in the corner)
        bb_final = None
        for p in all_parts2:
            if p.kind == 'tray' or (p.kind == 'block' and p.length > 0.08):
                l = p.length if p.length else 0
                if 0.09 < l < 0.15:
                    bb_final = p
                    break
        
        if bb_final is None:
            return s.fail('perception')
            
        # Find the SB
        sb_final = None
        for p in all_parts2:
            if p.kind == 'block' and 0.02 < (p.length if p.length else 0) < 0.06:
                sb_final = p
                break
        
        if sb_final is None:
            return s.fail('perception')
            
        # Target: on top of the big box
        dest = place_on(bb_final, sb_final)
        
        # Ensure we start from home to avoid unreachable errors
        r.home()
        
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

ACTION: TEST
