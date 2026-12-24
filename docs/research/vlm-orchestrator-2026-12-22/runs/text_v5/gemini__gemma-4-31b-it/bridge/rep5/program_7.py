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
    
    Design:
    - Bridge axis along X (az=0).
    - Center at [0.18, 0.0] to ensure all points are comfortably within the reachable 
      range (12-25 cm).
    - Pillars at [0.14, 0.0] and [0.22, 0.0].
    - Pillar-to-pillar center distance = 8 cm.
    - Gap = 8cm - pillar_width(~3cm) = 5cm (>= 4cm required).
    - Total span = 8cm + pillar_width(~3cm) = 11cm (<= plank_length 12-14cm).
    """

    def get_plank(parts):
        # Plank is significantly longer (12-14 cm) than pillars (~3 cm).
        for p in parts:
            if p.length > 0.1:
                return p
        return None

    def get_pillars(parts, exclude=()):
        # Pillars are small wooden blocks (~3 cm square).
        # We filter for blocks smaller than 6 cm.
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
        
        # Use the first two found pillars.
        p1, p2 = pillars[0], pillars[1]
        s.note(plank=plank.id, p1=p1.id, p2=p2.id)

    # 2. Bridge Planning
    # Center bridge at 0.18m to stay safely within 0.12m - 0.25m reachable range.
    bridge_center = np.array([0.18, 0.0])
    dist_between_pillars = 0.08
    pos1 = bridge_center - np.array([dist_between_pillars / 2, 0])
    pos2 = bridge_center + np.array([dist_between_pillars / 2, 0])

    # 3. Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        # Ensure pillar is aligned with the bridge axis.
        dest1 = place_at(pos1, z=0, orient=('faces', 0))
        # Use at='mid' to avoid any feature-seeking logic and ensure a stable side grasp.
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
            
        # Use the observed height of the pillars to determine the plank's z height.
        # We take the mean of the top faces of all identified pillars.
        current_pillars = get_pillars(sc.parts, exclude=[plank_now])
        valid_heights = [p.top for p in current_pillars if p.top is not None]
        if not valid_heights:
            p_height = 0.04 # Fallback to average pillar height.
        else:
            p_height = np.mean(valid_heights)

        # Reference point for the plank is the middle of its underside.
        # Align plank's long axis along the bridge axis (az=0).
        dest_plank = place_at(
            bridge_center, 
            z=p_height, 
            orient=('axis', 0)
        )
        
        # Use at='mid' to avoid knob-seeking or other specific feature grasps.
        held, why = pick_for(r, plank_now, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        # Use compliant=True to allow for small misalignments and reduce the 
        # risk of toppling the pillars upon contact.
        why = put(r, held, dest_plank, compliant=True)
        if why:
            return s.fail(why)

    return None
