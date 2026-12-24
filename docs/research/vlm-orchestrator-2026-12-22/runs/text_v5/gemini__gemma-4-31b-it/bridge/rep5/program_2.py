from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Two pillars (square blocks) and one plank (long flat block).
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
    # Target center for the bridge. 16cm is a safer, more reachable distance for the TCP.
    bridge_center = np.array([0.16, 0.0])
    
    # Distance between pillar centers: D.
    # Requirement: Gap (D - W) >= 0.04 and Span (D + W) <= Plank Length.
    # W ~ 0.03m, L ~ 0.13m. 
    # D = 0.075m => Gap ~ 0.045m, Span ~ 0.105m.
    dist_between_pillars = 0.075
    
    # Pillars will be placed along the Y-axis (tangential to the robot).
    # Azimuth for the plank's long axis will be pi/2.
    pos1 = bridge_center + np.array([0, -dist_between_pillars / 2])
    pos2 = bridge_center + np.array([0, dist_between_pillars / 2])
    
    # 3. Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        # Use orient=('faces', 0) for square blocks to ensure they are aligned.
        dest1 = place_at(pos1, z=0, orient=('faces', 0))
        held, why = pick_for(r, p1, dest1)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest1)
        if why:
            return s.fail(why)

    # 4. Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        sc = see(r)
        p2_now = sc.get(p2)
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
        sc = see(r)
        plank_now = sc.get(plank)
        if plank_now is None:
            return s.fail('perception')
            
        # Reference point of the plank is the middle of its underside.
        # It should be placed at the height of the pillars' tops.
        # Orientation axis along the line connecting pillars (Y-axis = pi/2).
        dest_plank = place_at(
            bridge_center, 
            z=pillar_height, 
            orient=('axis', np.pi/2),
            hover=pillar_height + 0.06 # Ensure it clears the standing pillars
        )
        
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    return None
