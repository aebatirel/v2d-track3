from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    The goal is to stand two pillars (square blocks) and lay a plank (flat block) 
    across them.
    
    Requirements:
    - Pillars stand upright.
    - Plank rests on both pillars.
    - Plank is level.
    - Clear gap between pillars >= 4 cm.
    """

    # 1. Perception: identify pillars and plank
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        parts = sc.parts
        if len(parts) < 3:
            return s.fail('perception')
        
        # Distinguish plank from pillars by height.
        # Plank is lying flat (top ~1cm), pillars are standing (top ~4cm).
        # We sort by top height; the shortest is the plank, the two tallest are pillars.
        sorted_parts = sorted(parts, key=lambda p: p.top)
        plank = sorted_parts[0]
        pillars = sorted_parts[-2:] 
        
        p1, p2 = pillars[0], pillars[1]
        pillar_height = p1.top
        s.note(plank=plank.id, p1=p1.id, p2=p2.id, h=pillar_height)

    # 2. Bridge Planning
    # The previous bridge_center (0.18, 0) was slightly too far for some grasps.
    # Move it closer to the arm's base (0.16, 0) to improve reachability.
    bridge_center = np.array([0.16, 0.0])
    
    # Distance between pillar centers (D).
    # Required: Gap (D - pillar_width) >= 0.04 and Span (D + pillar_width) <= plank_length.
    # Typical pillar_width ~ 0.03m, plank_length ~ 0.13m.
    # D = 0.08m => Gap ~ 0.05m, Span ~ 0.11m. This is safe.
    dist_between_pillars = 0.08
    
    # Positions for pillars along the X-axis.
    pos1 = bridge_center - np.array([dist_between_pillars / 2, 0])
    pos2 = bridge_center + np.array([dist_between_pillars / 2, 0])
    
    # 3. Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        # orient=('faces', 0) ensures the square block is aligned with the bridge axis.
        dest1 = place_at(pos1, z=0, orient=('faces', 0))
        held, why = pick_for(r, p1, dest1)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest1)
        if why:
            return s.fail(why)

    # 4. Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        # Look again to ensure p2 is still tracked correctly after the first put.
        sc = see(r)
        p2_now = sc.get(p2)
        if p2_now is None:
            # Attempt to find the other pillar if id tracking failed (fallback).
            p2_now = sc.find('block', exclude=(sc.get(p1) if sc.get(p1) else None))
            if p2_now is None:
                return s.fail('perception')
            
        dest2 = place_at(pos2, z=0, orient=('faces', 0))
        held, why = pick_for(r, p2_now, dest2)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest2)
        if why:
            return s.fail(why)

    # 5. Place the Plank
    with step(r, 'place_plank') as s:
        # Look again to find the plank's current position.
        sc = see(r)
        plank_now = sc.get(plank)
        if plank_now is None:
            # Use exclusion to avoid pillars.
            plank_now = sc.find('block', exclude=(sc.get(p1), sc.get(p2)))
            if plank_now is None:
                return s.fail('perception')
            
        # Reference point of the plank is the middle of its underside.
        # It should be placed at the height of the pillars' tops.
        # Orientation: long axis along X-axis (az=0).
        # Using default hover (z + 0.04) which is usually more reachable than a high manual hover.
        dest_plank = place_at(
            bridge_center, 
            z=pillar_height, 
            orient=('axis', 0)
        )
        
        # pick_for finds a grasp allowing the plank to be placed at the destination.
        # It typically chooses a grasp across the short side of a long block.
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    return None
