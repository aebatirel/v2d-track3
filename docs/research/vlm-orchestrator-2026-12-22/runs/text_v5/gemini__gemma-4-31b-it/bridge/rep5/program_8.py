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
    
    Design Strategy:
    - Bridge axis along X (az=0) to keep everything in the reachable zone (12-25 cm).
    - Pillars center-to-center distance: 8 cm.
    - Gap = 8cm - pillar_width(~3cm) = 5cm (meets the >= 4cm requirement).
    - Total span needed = 8cm + pillar_width(~3cm) = 11cm (fits within plank length 12-14cm).
    - Use 'at=mid' in pick_for to override specific feature logic (like knob or tray walls) 
      in case the plank or pillars are misidentified as lids or trays.
    - Use compliant=True and slow descent for the plank to avoid toppling pillars.
    """

    def get_plank(parts):
        # Plank is the longest part (12-14 cm).
        # Filter by length and width to be robust to kind misidentification.
        best_p = None
        for p in parts:
            if p.length > 0.10:
                if best_p is None or p.length > best_p.length:
                    best_p = p
        return best_p

    def get_pillars(parts, exclude=()):
        # Pillars are small square blocks (~3 cm).
        pillars = []
        for p in parts:
            if p not in exclude and p.length < 0.06:
                pillars.append(p)
        # Sort by length descending to get the most "block-like" ones.
        pillars.sort(key=lambda x: x.length, reverse=True)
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
    # Bridge center at 0.18m to stay safely within the 0.12m - 0.25m reach.
    bridge_center = np.array([0.18, 0.0])
    dist_between_pillars = 0.08 # 8 cm
    pos1 = bridge_center - np.array([dist_between_pillars / 2, 0])
    pos2 = bridge_center + np.array([dist_between_pillars / 2, 0])

    # 3. Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        # Pillar stands upright, aligned with bridge axis.
        dest1 = place_at(pos1, z=0, orient=('faces', 0))
        # Use at='mid' to avoid any feature-seeking logic (like for trays/lids).
        held, why = pick_for(r, p1, dest1, at='mid')
        if held is None:
            return s.fail(why)
        why = put(r, held, dest1)
        if why:
            return s.fail(why)

    # 4. Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        sc = see(r)
        # Track p2 by ID, fallback to geometry.
        p2_now = sc.get(p2)
        if p2_now is None:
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
            plank_now = get_plank(sc.parts)
            
        if plank_now is None:
            return s.fail('perception')
            
        # Determine the z height based on the observed top of the pillars.
        current_pillars = get_pillars(sc.parts, exclude=[plank_now])
        valid_heights = [p.top for p in current_pillars if p.top is not None]
        p_height = np.mean(valid_heights) if valid_heights else 0.04

        # Place plank centered, aligned with bridge axis.
        dest_plank = place_at(
            bridge_center, 
            z=p_height, 
            orient=('axis', 0),
            descent_speed=0.01 # Slower descent to minimize toppling.
        )
        
        # Use at='mid' to ensure the gripper treats the plank as a block, 
        # even if it is misidentified as a tray or lid.
        held, why = pick_for(r, plank_now, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        # compliant=True allows the plank to slide slightly if not perfectly aligned,
        # preventing it from knocking over the pillars.
        # open_to ensures the jaws open wide enough to release cleanly.
        why = put(r, held, dest_plank, compliant=True, open_to=plank_now.width + 0.01)
        if why:
            return s.fail(why)

    return None

