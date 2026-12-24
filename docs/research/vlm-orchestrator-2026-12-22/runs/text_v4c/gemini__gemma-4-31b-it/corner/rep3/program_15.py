from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box (BB) into the corner of an L-shaped fence and place a small box (SB) on top.
    
    Strategy:
    1. Perception: Identify BB, SB, and the Fence (back wall and side wall).
    2. Geometry: Calculate the target corner center based on fence positions.
    3. Push Sequence: 
       - Use the closed gripper as a plunger.
       - Push BB along X toward the back wall.
       - Push BB along Y toward the side wall.
       - Final diagonal/alignment push to ensure it's flush.
    4. Placement: Re-scan, pick SB, and place it centrally on top of the BB.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        
        # BB: Large square (~11cm).
        bb = None
        for p in all_parts:
            l = p.length if p.length else 0
            w = p.width if p.width else 0
            if 0.09 < l < 0.14 and 0.09 < w < 0.14:
                bb = p
                break
        
        # SB: Small cube (~3cm).
        sb = None
        for p in all_parts:
            l = p.length if p.length else 0
            if 0.02 < l < 0.06:
                sb = p
                break
        
        # Fence: everything else
        fence_parts = [p for p in all_parts if p is not bb and p is not sb]
        
        if bb is None or sb is None or not fence_parts:
            return s.fail('perception')

    with step(r, 'calculate_target') as s:
        # Combine all fence points to find the walls
        P_F = np.concatenate([np.array(p.P) for p in fence_parts])
        
        # Back wall: Generally the wall with the highest X coordinate
        x_back = np.max(P_F[:, 0])
        
        # Side wall: Points not on the back wall
        P_side = P_F[P_F[:, 0] < x_back - 0.02]
        if len(P_side) < 10:
            return s.fail('perception')
        y_side = np.median(P_side[:, 1])
        
        # Side wall direction: +1 if wall is to the right, -1 if to the left
        side_dir = 1 if y_side > bb.center[1] else -1
        
        # BB dimensions
        L_half = (bb.length if bb.length else 0.11) / 2.0
        t = 0.01 # wall thickness
        
        # Target center for BB flush against both walls
        x_target = x_back - t - L_half
        y_target = y_side - side_dir * (t + L_half)
        
        B_curr = np.array(bb.center)

    with step(r, 'push_box') as s:
        # Push height: Low to avoid tipping the 3cm box
        push_z = 0.015 
        r.open(0.0) # Use gripper as plunger
        
        # Phase 1: Push BB against back wall (+x direction)
        # Approach slightly behind the current position
        approach_x = B_curr[0] - 0.06
        r.move_line([approach_x, B_curr[1], push_z], topdown_R(0), 1.0)
        # Push slightly past the target X to ensure it hits the wall
        r.move_line([x_target + 0.03, B_curr[1], push_z], topdown_R(0), 2.0)
        
        # Phase 2: Push BB against side wall (±y direction)
        # Approach from the side opposite to the side wall
        approach_y = y_target - side_dir * (L_half + 0.06)
        r.move_line([x_target, approach_y, push_z], topdown_R(0), 1.0)
        # Push slightly past the target Y
        r.move_line([x_target, y_target + side_dir * 0.03, push_z], topdown_R(0), 2.0)
        
        # Phase 3: Final push into corner to ensure flushness
        # Approach from slightly below the target X
        r.move_line([x_target - 0.04, y_target, push_z], topdown_R(0), 1.0)
        r.move_line([x_target + 0.02, y_target, push_z], topdown_R(0), 1.5)
        
        r.open(0.08)
        r.home()

    with step(r, 'place_small_box') as s:
        # Re-scan to find the final positions of BB and SB
        sc2 = see(r)
        
        bb_final = None
        for p in sc2.all():
            l = p.length if p.length else 0
            if 0.09 < l < 0.15:
                bb_final = p
                break
        
        sb_final = None
        for p in sc2.all():
            l = p.length if p.length else 0
            if 0.02 < l < 0.06:
                sb_final = p
                break
        
        if bb_final is None or sb_final is None:
            return s.fail('perception')
            
        # Place small box on top of big box
        dest = place_on(bb_final, sb_final)
        
        held, why = pick_for(r, sb_final, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None
