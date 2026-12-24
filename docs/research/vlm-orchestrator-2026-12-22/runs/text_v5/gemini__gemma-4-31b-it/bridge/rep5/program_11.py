from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Goal: Stand two pillars and lay a plank across them.
    
    Design Strategy:
    - Identify parts by geometry to be robust against misclassification (plank can look like tray/lid).
    - Use bridge axis along X (az=0) for reachability.
    - Centers at [0.15, 0.0] and [0.23, 0.0] create a ~8cm center-to-center distance, 
      resulting in a ~5cm clear gap (meets >= 4cm requirement).
    - Force a block-style grasp for the plank if the library misidentifies it as a tray/lid.
    - Use slow descent and compliance for the plank to avoid toppling pillars.
    """

    def find_plank(sc):
        # Plank is the longest part (12-14 cm).
        best_p = None
        for p in sc.parts:
            if p.length > 0.10:
                if best_p is None or p.length > best_p.length:
                    best_p = p
        return best_p

    def find_pillars(sc, exclude=()):
        # Pillars are small square blocks.
        pillars = []
        for p in sc.parts:
            if p not in exclude and p.length < 0.07:
                pillars.append(p)
        # Sort by length to prioritize most block-like objects.
        pillars.sort(key=lambda x: x.length, reverse=True)
        return pillars

    # 1. Initial Perception
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        plank = find_plank(sc)
        pillars = find_pillars(sc, exclude=[plank] if plank else [])
        
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        s.note(plank=plank.id, p1=p1.id, p2=p2.id)

    # 2. Bridge Planning
    # Centers at 0.15 and 0.23 are safe within the 0.12-0.25m reach range.
    pos1 = np.array([0.15, 0.0])
    pos2 = np.array([0.23, 0.0])
    bridge_center = (pos1 + pos2) / 2

    # 3. Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        sc = see(r)
        p1_now = sc.get(p1)
        if p1_now is None:
            # Fallback search
            p1_now = find_pillars(sc, exclude=[find_plank(sc)])[0] if find_pillars(sc, exclude=[find_plank(sc)]) else None
        if p1_now is None: return s.fail('perception')
        
        dest1 = place_at(pos1, z=0, orient=('faces', 0))
        held, why = pick_for(r, p1_now, dest1, at='mid')
        if held is None: return s.fail(why)
        if put(r, held, dest1): return s.fail('dropped')

    # 4. Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        sc = see(r)
        p2_now = sc.get(p2)
        if p2_now is None:
            # Find the pillar that isn't the one we just placed at pos1
            all_p = find_pillars(sc, exclude=[find_plank(sc)])
            p2_now = next((p for p in all_p if np.linalg.norm(p.center - pos1) > 0.05), None)
        if p2_now is None: return s.fail('perception')
        
        dest2 = place_at(pos2, z=0, orient=('faces', 0))
        held, why = pick_for(r, p2_now, dest2, at='mid')
        if held is None: return s.fail(why)
        if put(r, held, dest2): return s.fail('dropped')

    # 5. Place the Plank
    with step(r, 'place_plank') as s:
        sc = see(r)
        plank_now = sc.get(plank) or find_plank(sc)
        if plank_now is None: return s.fail('perception')
        
        # Determine target height from current pillars
        curr_pillars = find_pillars(sc, exclude=[plank_now])
        p_height = np.mean([p.top for p in curr_pillars if p.top]) if curr_pillars else 0.04

        dest_plank = place_at(
            bridge_center, 
            z=p_height, 
            orient=('axis', 0),
            descent_speed=0.01 # Slow descent to prevent toppling
        )
        
        # Handle misclassification (tray/lid) by bypassing kind-specific pick_for logic
        if plank_now.kind in ['tray', 'lid']:
            # plan_grasp az is the direction of the jaws. 
            # To grasp across the width, jaws point along the long axis.
            az = plank_now.axis
            grasp = plan_grasp(r, plank_now.center, plank_now.width, plank_now.top, az=az)
            held = pick(r, grasp)
        else:
            held, why = pick_for(r, plank_now, dest_plank, at='mid')
            if held is None: return s.fail(why)
        
        if held is None: return s.fail('grasp_miss')
        
        # compliant=True allows the plank to slide slightly into place without tipping pillars
        if put(r, held, dest_plank, compliant=True): return s.fail('dropped')

    return None
