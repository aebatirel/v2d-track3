from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    Goal: Stand two pillars and lay a plank across them.
    
    Design Strategy:
    - Identify parts by geometry to be robust against misclassification.
    - Use bridge axis along X (az=0) for optimal reachability.
    - Centers at [0.16, 0.0] and [0.24, 0.0] create an 8cm center-to-center distance, 
      resulting in a ~5cm clear gap (meets >= 4cm requirement).
    - Identify the plank as the longest part and pillars as the remaining small blocks.
    - Use compliant=True and very slow descent for the plank to avoid toppling the pillars.
    - Implement a recovery mechanism for pick_for failures to handle misclassifications.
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
        # Pillars are small square blocks (~3 cm side).
        # We identify them as anything not the plank and not too long.
        pillars = []
        for p in sc.parts:
            if p not in exclude and p.length < 0.07:
                pillars.append(p)
        # Sort by height to maintain consistent ordering.
        pillars.sort(key=lambda x: x.top if x.top else 0, reverse=True)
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
    # X-axis is the most reachable for the SO-101.
    pos1 = np.array([0.16, 0.0])
    pos2 = np.array([0.24, 0.0])
    bridge_center = (pos1 + pos2) / 2

    # Helper function to pick and put with a simple recovery loop
    def safe_place(part_id, target_pos, orient_val, name):
        with step(r, name) as s:
            for attempt in range(2):
                sc = see(r)
                # Find the part by ID, if not found, find the best match by geometry
                p_now = sc.get(part_id)
                if p_now is None:
                    # Try to find a pillar that isn't the plank and isn't at the other target pos
                    all_p = find_pillars(sc, exclude=[find_plank(sc)])
                    # Filter out parts already placed at a target position
                    p_now = next((p for p in all_p if np.linalg.norm(p.center - target_pos) > 0.03), None)
                
                if p_now is None:
                    s.note(attempt=attempt, msg="part not found")
                    continue

                dest = place_at(target_pos, z=0, orient=orient_val)
                held, why = pick_for(r, p_now, dest, at='mid')
                if held is None:
                    s.note(attempt=attempt, why=why)
                    continue
                
                res = put(r, held, dest)
                if res:
                    s.note(attempt=attempt, res=res)
                    continue
                
                return None # Success

            return 'perception' if 'perception' in str(why) else why

    # 3. Place Pillar 1
    res1 = safe_place(p1.id, pos1, ('faces', 0), 'place_pillar_1')
    if res1: return res1

    # 4. Place Pillar 2
    res2 = safe_place(p2.id, pos2, ('faces', 0), 'place_pillar_2')
    if res2: return res2

    # 5. Place the Plank
    with step(r, 'place_plank') as s:
        # Refresh scene to get current state of pillars
        sc = see(r)
        plank_now = sc.get(plank) or find_plank(sc)
        if plank_now is None:
            return s.fail('perception')
        
        # Use an average height from the pillars seen to be precise.
        curr_pillars = find_pillars(sc, exclude=[plank_now])
        p_height = np.mean([p.top for p in curr_pillars if p.top]) if curr_pillars else 0.04

        # Place the plank across the pillars. 
        # Orient long axis along X (az=0).
        dest_plank = place_at(
            bridge_center, 
            z=p_height, 
            orient=('axis', 0),
            descent_speed=0.005 # Very slow to prevent toppling
        )
        
        held, why = pick_for(r, plank_now, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        # Use compliant=True so the plank settles on the pillars without pushing them over.
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s.fail(res)

    return None

