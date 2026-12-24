from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Goal: Stand two pillars and lay a plank across them.
    
    Requirements:
    - Pillars stand upright (< 8 deg).
    - Plank rests on both pillars (within 4 mm of top centre).
    - Plank level (< 8 deg).
    - Clear gap between pillars >= 4 cm.
    """

    def get_plank(parts):
        # Plank is long (12-14 cm), pillars are small (~3 cm).
        for p in parts:
            if p.length > 0.1:
                return p
        return None

    def get_pillars(parts, exclude=()):
        # Pillars are small blocks (~3 cm square).
        pillars = []
        for p in parts:
            if p not in exclude and p.length < 0.06:
                pillars.append(p)
        return pillars

    # 1. Initial Perception
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        plank = get_plank(sc.parts)
        pillars = get_pillars(sc.parts)
        
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        s.note(plank=plank.id, p1=p1.id, p2=p2.id)

    # 2. Bridge Planning
    # Reachable range is roughly 12-25 cm from base.
    # We place the bridge along the X-axis.
    bridge_center = np.array([0.16, 0.0])
    # distance between pillar centers = 8 cm.
    # Gap = 8cm - pillar_width(~3cm) = 5cm (>= 4cm required).
    # Span = 8cm + pillar_width(~3cm) = 11cm (<= plank_length 12-14cm).
    dist_between_pillars = 0.08
    pos1 = bridge_center - np.array([dist_between_pillars / 2, 0])
    pos2 = bridge_center + np.array([dist_between_pillars / 2, 0])

    # 3. Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        # Ensure square pillar is aligned with the bridge axis.
        dest1 = place_at(pos1, z=0, orient=('faces', 0))
        # Use at='mid' to ensure a side-grasp regardless of identified 'kind'.
        held, why = pick_for(r, p1, dest1, at='mid')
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
            # Fallback to geometry if ID tracking failed.
            exclude_list = [p for p in [sc.get(p1), sc.get(plank)] if p is not None]
            pillars_now = get_pillars(sc.parts, exclude=exclude_list)
            p2_now = pillars_now[0] if pillars_now else None
            
        if p2_now is None:
            return s.fail('perception')
            
        dest2 = place_at(pos2, z=0, orient=('faces', 0))
        held, why = pick_for(r, p2_now, dest2, at='mid')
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
            # Fallback to geometry.
            plank_now = get_plank(sc.parts)
            
        if plank_now is None:
            return s.fail('perception')
            
        # Use the height of the pillars to set the plank's underside height.
        # Re-find pillars to get the most current 'top' height.
        current_pillars = get_pillars(sc.parts, exclude=[plank_now])
        if not current_pillars:
            # Fallback to average height if only one pillar is seen.
            p_height = 0.04 
        else:
            p_height = np.mean([p.top for p in current_pillars])

        # Reference point is the middle of the underside.
        # Orient the plank's long axis along the bridge axis (az=0).
        dest_plank = place_at(
            bridge_center, 
            z=p_height, 
            orient=('axis', 0)
        )
        
        # Use at='mid' to avoid knob-seeking if seen as a 'lid'.
        held, why = pick_for(r, plank_now, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    return None
