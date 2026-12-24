from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge using two pillars and one plank.
    
    Plan:
    1. Identify the two pillars and the plank based on their length (the plank is the longest).
    2. Position the two pillars at target locations that ensure a clear gap >= 4cm.
    3. Place the plank across the tops of the pillars.
    
    Engineering Choices:
    - Target X-position = 0.22m: Moved slightly further from the base (from 0.18m) to provide
      better reachability and wrist room for the plank's long-axis orientation (azimuth pi/2).
    - Pillar Targets: (0.22, -0.04) and (0.22, 0.04).
      Center-to-center distance = 8cm. Pillar width is ~3cm.
      Expected clear gap = 8 - 3 = 5cm (satisfies >= 4cm).
    - Plank Orientation: Axis along the Y-axis (azimuth pi/2) to span the pillars.
    - Perception: Rely on length to distinguish the plank from pillars, as the library
      often misclassifies the flat plank as a 'tray' or 'lid'.
    - Stability and Robustness:
        - Use 'at=mid' for all picks to avoid reliance on misclassified features (like knobs).
        - Use 'track_max=None' for the plank to avoid false 'grasp_miss' labels due to its thinness.
        - High lift (0.05m) to avoid knocking over previously placed pillars.
        - 'compliant=True' and slow 'descent_speed=0.01' for the plank to prevent toppling pillars.
    """

    # Targets
    P1_TARGET = (0.22, -0.04)
    P2_TARGET = (0.22, 0.04)
    C_TARGET = (0.22, 0.0)
    PLANK_ORIENT = ('axis', math.pi / 2)

    # --- Step 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Identify parts by length (Plank is ~13cm, Pillars are ~4cm)
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        p1_seen = pillars_seen[0]
        p2_seen = pillars_seen[1]
        
        # Use the pillar's top height for the bridge surface
        pillar_top = p1_seen.top

    # --- Step 2: Position Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_TARGET, z=0.0)
        # Generic mid-height grasp and high lift to keep the workspace clear.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.05)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 3: Position Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_TARGET, z=0.0)
        # Using the cached Part object for pillar 2.
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.05)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 4: Place the Plank ---
    with step(r, 'place_plank') as s:
        # Look again to find the plank, as its classification might have shifted or it may have moved.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s.fail('perception')
        
        # The plank remains the longest object.
        plank_final = sorted(all_parts_final, key=lambda b: b.length, reverse=True)[0]
        
        # Target the plank to sit on top of the pillars.
        # Small gap (0.005m) avoids crushing the pillars; compliant=True manages precision.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=PLANK_ORIENT, gap=0.005, descent_speed=0.01)
        
        # 'track_max=None' is essential for thin objects to prevent false grasp failures.
        held, why = pick_for(r, plank_final, dest_plank, at='mid', lift=0.05, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Compliance ensures a soft touchdown, which is critical for not toppling the pillars.
        if put(r, held, dest_plank, compliant=True):
            return s.fail('dropped')

    return None

