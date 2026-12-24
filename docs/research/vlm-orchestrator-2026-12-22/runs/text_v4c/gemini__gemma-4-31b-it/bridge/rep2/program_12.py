from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank based on size.
    2. Move the pillars to target positions that create a clear gap of >= 4 cm.
    3. Place the plank across the tops of the pillars.
    
    Engineering Choices:
    - Pillar Targets: (0.20, -0.04) and (0.20, 0.04).
      Center-to-center distance = 8 cm. 
      Expected pillar width = 3 cm. 
      Clear gap = 8 - 3 = 5 cm (satisfies >= 4 cm).
      Total span = 8 cm. Plank length is 12-14 cm, so it will overlap both pillars.
    - X = 0.20m is well within the robot's reachable and manipulatable workspace.
    - We preserve the 'kind' detected by the library for each part. Overriding the kind
      to 'block' can cause perception failures during pick_for's internal retries if the
      simulator sees the part as a 'tray' or 'lid'.
    - Using a high lift (0.05m) to ensure the arm doesn't knock over existing parts.
    - For the plank, we use 'track_max=None' because its thin profile often produces noisy
      jaw gap measurements.
    - 'compliant=True' for the plank placement to avoid toppling the pillars.
    """

    # Targets
    P1_TARGET = (0.20, -0.04)
    P2_TARGET = (0.20, 0.04)
    C_TARGET = (0.20, 0.0)
    # Plank must span the pillars (which are separated along the Y axis), 
    # so the plank's long axis must be roughly along the Y axis (azimuth pi/2).
    PLANK_ORIENT = ('axis', math.pi / 2)

    # --- Step 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The plank is the longest object in the scene.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        p1_seen = pillars_seen[0]
        p2_seen = pillars_seen[1]
        
        # Note the pillar height for the final placement of the plank.
        # Both pillars are identical in height.
        pillar_top = p1_seen.top

    # --- Step 2: Position Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_TARGET, z=0.0)
        # Use mid-height grasp for stability.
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
        # Re-see the scene to update the plank's position, as it might have shifted.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s.fail('perception')
        
        # Again, the plank is the longest part.
        plank_final = sorted(all_parts_final, key=lambda b: b.length, reverse=True)[0]
        
        # Place the plank across the tops of the pillars.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=PLANK_ORIENT, gap=0.002)
        
        # Thin parts (planks) can have noisy gap readings; track_max=None ignores that.
        held, why = pick_for(r, plank_final, dest_plank, at='mid', lift=0.05, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Use compliance during descent to avoid pushing the pillars over.
        if put(r, held, dest_plank, compliant=True):
            return s.fail('dropped')

    return None

