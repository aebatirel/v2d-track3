from lib4 import *
import math

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars and the plank from the initial scene.
    2. Move the plank to a safe 'aside' position first to avoid bumping it while moving pillars.
    3. Move the two pillars to target positions that ensure a clear gap of ~4 cm and good support.
    4. Place the plank across the tops of the pillars.
    
    Engineering choices:
    - Bridge center is placed at X=0.18m to improve reachability and wrist roll compared to X=0.20m.
    - Pillars are placed at Y = +/- 0.035m. This creates a center-to-center distance of 7 cm.
      With pillars ~3 cm wide, the clear gap is approx 4 cm (meeting the requirement).
    - The plank (12-14 cm long) will extend ~2.5-3.5 cm past the pillar centers, ensuring it
      rests securely on the tops.
    - Moving the plank first prevents the 'perception' failure where the plank is displaced
      or obscured by moved pillars.
    - Use 'compliant=True' when placing the plank to avoid toppling the pillars.
    """

    # Target coordinates for stability, gap requirements, and reachability.
    C_TARGET = (0.18, 0.0)
    P1_TARGET = (0.18, -0.035)
    P2_TARGET = (0.18, 0.035)
    
    # Target orientation for the plank: along the Y-axis.
    PLANK_ORIENT = ('axis', math.pi / 2)

    # --- Step 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The plank is the longest object.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank_seen = sorted_parts[0]
        pillars_seen = sorted_parts[1:]
        
        if len(pillars_seen) < 2:
            return s.fail('perception')
        
        p1_seen = pillars_seen[0]
        p2_seen = pillars_seen[1]
        
        # Force 'block' classification for consistent mid-height grasping.
        plank_seen.kind = 'block'
        p1_seen.kind = 'block'
        p2_seen.kind = 'block'
        
        # Pillar height used for the bridge deck.
        pillar_top = p1_seen.top

    # --- Step 2: Clear the Plank ---
    # Move the plank aside so it doesn't get bumped while positioning pillars.
    with step(r, 'clear_plank') as s:
        # Place the plank 10cm away from its current center.
        dest_aside = place_aside(r, plank_seen, dist=0.10, scene=sc)
        if dest_aside is None:
            return s.fail('unreachable')
            
        held, why = pick_for(r, plank_seen, dest_aside, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest_aside):
            return s.fail('dropped')

    # --- Step 3: Position Pillar 1 ---
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_TARGET, z=0.0)
        # Mid-height grasp for stability.
        held, why = pick_for(r, p1_seen, dest1, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest1):
            return s.fail('dropped')

    # --- Step 4: Position Pillar 2 ---
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_TARGET, z=0.0)
        held, why = pick_for(r, p2_seen, dest2, at='mid', lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        
        if put(r, held, dest2):
            return s.fail('dropped')

    # --- Step 5: Place the Plank ---
    with step(r, 'place_plank') as s:
        # Re-see the scene to find the plank in its 'aside' position.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s.fail('perception')
        
        # The plank is still the longest part.
        plank_final = sorted(all_parts_final, key=lambda b: b.length, reverse=True)[0]
        plank_final.kind = 'block'
        
        # Target is the top of the pillars. 
        # We set z slightly higher (gap=0.002) and use compliant=True.
        dest_plank = place_at(C_TARGET, z=pillar_top, orient=PLANK_ORIENT, gap=0.002)
        
        held, why = pick_for(r, plank_final, dest_plank, lift=0.03, retries=3, track_max=None)
        if held is None:
            return s.fail(why)
        
        # compliant=True allows the plank to settle without tipping the pillars.
        if put(r, held, dest_plank, compliant=True):
            return s.fail('dropped')

    return None

