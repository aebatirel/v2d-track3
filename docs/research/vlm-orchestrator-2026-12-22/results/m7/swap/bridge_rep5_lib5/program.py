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
        # Plank is lying flat (thickness 1.0-1.4cm), pillars are standing (height 3.5-4.5cm).
        # Sorting by top height ensures the shortest is the plank and the tallest are the pillars.
        sorted_parts = sorted(parts, key=lambda p: p.top)
        plank = sorted_parts[0]
        pillars = sorted_parts[-2:] 
        
        p1, p2 = pillars[0], pillars[1]
        # Use the average height of pillars for the plank's placement height.
        pillar_height = (p1.top + p2.top) / 2.0
        s.note(plank=plank.id, p1=p1.id, p2=p2.id, h=pillar_height)

    # 2. Bridge Planning
    # The arm's reachable range is roughly 12-25 cm.
    # bridge_center at (0.16, 0) ensures that both pillar positions and the plank center
    # are well within the workspace.
    bridge_center = np.array([0.16, 0.0])
    
    # Distance between pillar centers (D).
    # Pillar width W ~ 3 cm. 
    # Gap = D - W = 0.08 - 0.03 = 0.05 m (5 cm), which satisfies the >= 4 cm requirement.
    # Span = D + W = 0.08 + 0.03 = 0.11 m (11 cm), which is less than the plank length (12-14 cm).
    dist_between_pillars = 0.08
    
    # Positions for pillars along the X-axis.
    pos1 = bridge_center - np.array([dist_between_pillars / 2, 0])
    pos2 = bridge_center + np.array([dist_between_pillars / 2, 0])
    
    # 3. Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        # orient=('faces', 0) ensures the square pillar is aligned with the bridge axis (X-axis).
        dest1 = place_at(pos1, z=0, orient=('faces', 0))
        held, why = pick_for(r, p1, dest1)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest1)
        if why:
            return s.fail(why)

    # 4. Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        # Look again to update positions and ensure p2 is still tracked.
        sc = see(r)
        p2_now = sc.get(p2)
        if p2_now is None:
            # Fallback: find the block that isn't the plank or the first pillar.
            p2_now = sc.find('block', exclude=(sc.get(plank), sc.get(p1)))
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
            # Fallback: find the block that isn't one of the two pillars.
            plank_now = sc.find('block', exclude=(sc.get(p1), sc.get(p2)))
            if plank_now is None:
                return s.fail('perception')
            
        # The reference point of the plank is the middle of its underside.
        # To lay it across the pillars, the underside must be at the pillars' height.
        # Orientation: long axis along the X-axis (az=0).
        dest_plank = place_at(
            bridge_center, 
            z=pillar_height, 
            orient=('axis', 0)
        )
        
        # pick_for plans a grasp that allows the plank to be placed at the destination.
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    return None

