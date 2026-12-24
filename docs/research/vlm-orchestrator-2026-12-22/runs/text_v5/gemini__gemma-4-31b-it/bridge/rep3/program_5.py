from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge from two pillars and a plank.
    - Identify the pillars and the plank from the initial scene.
    - To avoid collisions and perception issues, move the plank to a temporary 'aside' location first.
    - Position the two pillars at a distance that ensures a clear gap of at least 4cm.
    - Finally, lay the plank across the top of the pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # Identify the three blocks: pillars are the taller ones, plank is the shortest.
        # Use a broad search for 'block' and 'lid' to be robust to misclassification.
        candidates = sc.all('block') + sc.all('lid')
        if len(candidates) < 3:
            return s.fail('perception')
        
        # Sort by height (top)
        sorted_candidates = sorted(candidates, key=lambda b: b.top, reverse=True)
        pillars = sorted_candidates[:2]
        plank = sorted_candidates[-1]
        
        # Average pillar height for the plank's target z
        pillar_height = (pillars[0].top + pillars[1].top) / 2.0
        s.note(pillar_height=pillar_height)

    # --- 1. Move plank aside ---
    # This prevents the robot from knocking the plank over while placing pillars,
    # and prevents the plank from interfering with the pillar placements.
    with step(r, 'plank_aside') as s:
        # Move the plank 10cm away from its current position.
        aside_place = place_aside(r, plank, dist=0.10)
        if aside_place is None:
            return s.fail('unreachable')
        
        held_plank, why = pick_for(r, plank, aside_place)
        if held_plank is None:
            return s.fail(why)
        
        why = put(r, held_plank, aside_place)
        if why:
            return s.fail(why)

    # --- 2. Place Pillars ---
    # Target Layout:
    # Center-to-center distance D = 0.08m (8cm).
    # Max pillar width W = 0.03m (3cm).
    # Gap = D - W = 8cm - 3cm = 5cm (safely > 4cm requirement).
    # Plank length is 12-14cm, so a span of 8cm + 3cm = 11cm fits easily.
    p1_xy = (0.18, -0.04)
    p2_xy = (0.18, 0.04)

    # Move Pillar 1
    with step(r, 'place_pillar_1') as s:
        # Re-see to ensure coordinates are current
        sc_p1 = see(r)
        pill1 = sc_p1.get(pillars[0])
        if pill1 is None:
            # Fallback: find the nearest block that isn't the plank (which is now 'aside')
            pill1 = sc_p1.find('block', exclude=[sc_p1.find('lid')]) # approximation
            if pill1 is None: return s.fail('perception')

        dest1 = place_at(p1_xy, z=0.0)
        held1, why = pick_for(r, pill1, dest1)
        if held1 is None:
            return s.fail(why)
        why = put(r, held1, dest1)
        if why:
            return s.fail(why)

    # Move Pillar 2
    with step(r, 'place_pillar_2') as s:
        sc_p2 = see(r)
        pill2 = sc_p2.get(pillars[1])
        if pill2 is None:
            # Fallback: find remaining pillar
            pill2 = sc_p2.find('block', exclude=[sc_p2.get(pillars[0])])
            if pill2 is None: return s.fail('perception')

        dest2 = place_at(p2_xy, z=0.0)
        held2, why = pick_for(r, pill2, dest2)
        if held2 is None:
            return s.fail(why)
        why = put(r, held2, dest2)
        if why:
            return s.fail(why)

    # --- 3. Place Plank Across ---
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        # Find the plank again (it might have changed identity/kind)
        # The plank is the shortest part, and is likely not at p1 or p2.
        plank_final = None
        all_parts = sc_final.all()
        for p in all_parts:
            # It's the plank if it's significantly shorter than the pillars 
            # and not sitting on top of a pillar.
            if p.top < (pillar_height - 0.01):
                plank_final = p
                break
        
        if plank_final is None:
            return s.fail('perception')

        # Target: Center of the bridge, long axis aligned with the pillars (Y-axis).
        plank_xy = (0.18, 0.0)
        plank_az = math.pi / 2 
        
        dest_plank = place_at(plank_xy, z=pillar_height, orient=('axis', plank_az))
        
        # Use a very slow descent to ensure the pillars are not knocked over.
        dest_plank.descent_speed = 0.01 
        
        held_plank, why = pick_for(r, plank_final, dest_plank)
        if held_plank is None:
            return s.fail(why)
        
        why = put(r, held_plank, dest_plank)
        if why:
            return s.fail(why)

    return None

