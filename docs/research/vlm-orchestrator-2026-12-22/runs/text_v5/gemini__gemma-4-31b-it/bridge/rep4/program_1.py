from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify the two pillars (square blocks) and the plank (long flat block).
    2. Move the pillars to target positions that are reachable and spaced
       appropriately (e.g., 8 cm apart) to support the plank.
    3. Place the plank across the tops of the two pillars.
    """

    # Constants for the bridge geometry
    BRIDGE_CENTER = np.array([0.18, 0.0])
    BRIDGE_AXIS_AZ = np.pi / 2  # Along the Y axis
    PILLAR_DISTANCE = 0.08      # 8 cm apart
    # The gap will be PILLAR_DISTANCE - pillar_width approx 8cm - 3cm = 5cm (> 4cm)
    # The span is PILLAR_DISTANCE approx 8cm (< plank_length approx 13cm)

    # 1. Perception: Find pillars and plank
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # The plank is the longest block
        plank = max(blocks, key=lambda b: b.length)
        # The others are the pillars
        pillars = [b for b in blocks if b != plank]
        if len(pillars) < 2:
            return s.fail('perception')
        
        # Target positions for the pillars relative to the bridge center
        # We use the Y axis for the bridge's span
        axis_vec = np.array([np.cos(BRIDGE_AXIS_AZ), np.sin(BRIDGE_AXIS_AZ)])
        p1_target = BRIDGE_CENTER - (PILLAR_DISTANCE / 2) * axis_vec
        p2_target = BRIDGE_CENTER + (PILLAR_DISTANCE / 2) * axis_vec
        
        # we'll track targets in a list
        pillar_targets = [p1_target, p2_target]
        
    # 2. Position the Pillars
    # We move pillars one by one to their target spots.
    for i in range(2):
        pillar = pillars[i]
        target_xy = pillar_targets[i]
        
        with step(r, f'move_pillar_{i+1}') as s:
            # Pillars are square blocks; align faces with the X/Y axes for stability.
            # orient=('faces', 0.0) puts a side normal along +X.
            dest = place_at(target_xy, z=0.0, orient=('faces', 0.0))
            
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
            
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # 3. Position the Plank
    # We need to see again to get accurate updated positions and heights of the pillars.
    with step(r, 'final_look') as s:
        sc = see(r)
        # Re-identify parts to ensure we have current handles
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        plank = max(blocks, key=lambda b: b.length)
        # Find the pillars again to get their top heights
        # They should be near the targets we set.
        p1_actual = sc.find('block', near=p1_target, within=0.05)
        p2_actual = sc.find('block', near=p2_target, within=0.05)
        
        if p1_actual is None or p2_actual is None:
            return s.fail('perception')
        
        # Use the top height of one of the pillars as the plank's resting height.
        pillar_top = p1_actual.top

    with step(r, 'place_plank') as s:
        # Plank should be centered at BRIDGE_CENTER and aligned with BRIDGE_AXIS_AZ.
        # Its underside should be at pillar_top.
        # To avoid collisions during descent, we specify 'clear' regions.
        clear_regions = [
            (p1_actual.center, 0.03, pillar_top),
            (p2_actual.center, 0.03, pillar_top)
        ]
        
        dest_plank = place_at(
            BRIDGE_CENTER, 
            z=pillar_top, 
            orient=('axis', BRIDGE_AXIS_AZ),
            clear=clear_regions
        )
        
        held, why = pick_for(r, plank, dest_plank)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    return None

