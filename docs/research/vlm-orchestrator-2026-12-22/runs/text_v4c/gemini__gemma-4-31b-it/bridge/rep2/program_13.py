from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge using two pillars and one plank.
    
    Plan:
    1. Identify the two pillars and the plank based on their length.
    2. Position the two pillars at target locations that ensure a clear gap >= 4cm.
    3. Place the plank across the tops of the pillars.
    
    Engineering Choices:
    - Pillar Targets: (0.22, -0.04) and (0.22, 0.04). 
      Center-to-center distance = 8cm. Pillar width is ~3cm. 
      Expected clear gap = 8 - 3 = 5cm (satisfies >= 4cm).
    - Bridge X-position = 0.22m: This is a reliable middle-ground for reachability 
      of the SO-101 arm and avoids the base collisions.
    - Plank Orientation: Axis along the Y-axis (azimuth pi/2) to span the pillars.
    - Perception: Identify the plank as the longest part. The library may misclassify 
      the plank as a 'lid' or 'tray' due to noise; we rely on length and use 'at=mid' 
      to avoid feature-specific grasps (like a lid's knob).
    - Stability: 
        - Use 'at=mid' for all picks for stability.
        - Use a high lift (0.05m) to avoid knocking over pillars.
        - Use 'compliant=True' and a small gap (0.005m) for plank placement to 
          prevent toppling the pillars during the descent.
        - Use 'track_max=None' for the plank because its thinness can cause 
          noisy jaw-gap readings.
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
        
        # The plank is always the longest object.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        p1_seen = pillars_seen[0]
        p2_seen = pillars_seen[1]
        
        # Record the pillar height for the plank placement.
        pillar_top = p1_seen.top

    # --- Step 2: Position Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_TARGET, z=0.0)
        # 'at=mid' avoids issues if the pillar is seen as a different kind.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.05)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 3: Position Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.05)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 4: Place the Plank ---
    with step(r, 'place_plank') as s:
        # Update scene to find the current position of the plank.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s.fail('perception')
        
        # The plank remains the longest part.
        plank_final = sorted(all_parts_final, key=lambda b: b.length, reverse=True)[0]
        
        # Target the plank to sit exactly on the pillar tops.
        # A slight gap helps prevent crushing the pillars.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=PLANK_ORIENT, gap=0.005)
        
        # 'track_max=None' is essential for thin planks to avoid false 'grasp_miss'.
        held, why = pick_for(r, plank_final, dest_plank, at='mid', lift=0.05, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Use compliance to ensure a soft touchdown and avoid toppling the pillars.
        if put(r, held, dest_plank, compliant=True):
            return s.fail('dropped')

    return None
