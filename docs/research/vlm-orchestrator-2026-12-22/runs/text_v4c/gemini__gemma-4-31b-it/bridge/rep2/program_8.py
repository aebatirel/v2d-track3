from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank. 
       The plank is the longest object; pillars are the shorter ones.
    2. Ensure all parts are treated as 'block' for grasping to use 
       the generic block grasp (mid-height, square to axis), 
       avoiding issues with misclassifications like 'tray' or 'lid'.
    3. Move the first pillar to a target position (standing).
    4. Move the second pillar to a target position (standing), ensuring a gap >= 4 cm.
    5. Place the plank across the tops of the two pillars, keeping it level.
    """

    # Target coordinates for the pillars and the center of the plank.
    # Distance between P1 and P2 is 10 cm.
    # With pillar width ~3 cm, the clear gap is ~7 cm (well above 4 cm required).
    # Positions are kept in a stable reach zone (~16 cm from base).
    P1_TARGET = (0.16, -0.05)
    P2_TARGET = (0.16, 0.05)
    C_TARGET = (0.16, 0.0)

    # --- Step 1: Perception & Identification ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Get all perceived parts regardless of their classification.
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Separate plank (longest) from pillars (shorter).
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        # Select the first two as pillars.
        p1_seen = pillars_seen[0]
        p2_seen = pillars_seen[1]
        
        # Force 'block' kind to avoid specific grasp logic for 'tray' or 'lid'
        # which might cause grasp_miss or incorrect grasping on a flat plank.
        plank_seen.kind = 'block'
        p1_seen.kind = 'block'
        p2_seen.kind = 'block'
        
        # Record height of a pillar for the plank's placement.
        pillar_top = p1_seen.top

    # --- Step 2: Move Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_TARGET, z=0.0)
        
        # Use 'mid' grasp for pillars to ensure they are picked up securely.
        # track_max=None prevents failure due to small tracking errors on light blocks.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 3: Move Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_TARGET, z=0.0)
        
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 4: Place the Plank ---
    with step(r, 'place_plank') as s:
        # Refresh view to get the updated plank position.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s.fail('perception')
        
        # The plank is the longest part.
        plank_final = sorted(all_parts_final, key=lambda b: b.length, reverse=True)[0]
        plank_final.kind = 'block'
        
        # The plank's reference point (underside) should be at the pillar top height.
        # Orientation goal: 'axis' along the Y-axis (pi/2) to span P1 and P2.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=('axis', math.pi/2))
        
        # Grasp the plank. Use retries=3 to be more robust against slips.
        held, why = pick_for(r, plank_final, dest_plank, lift=0.03, retries=3, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest_plank):
            return s.fail('dropped')

    return None
