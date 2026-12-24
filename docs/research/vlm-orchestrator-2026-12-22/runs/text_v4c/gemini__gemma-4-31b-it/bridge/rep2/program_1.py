from lib4 import *

def run(r, sk):
    """
    Task: Build a toy bridge.
    Plan:
    1. Identify the two pillars (standing blocks) and the plank (flat block).
    2. Move the pillars to target positions that are reachable and separated 
       by a distance D such that the plank can span them while leaving a gap >= 4cm.
    3. Place the plank across the top of the two pillars.
    """
    
    # Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            # We expect exactly 3 blocks: 2 pillars and 1 plank.
            return s.fail('perception')
        
        # Distinguish the plank from the pillars.
        # The plank is long and flat, while the pillars are short and square.
        # The plank will have the largest length among the blocks.
        plank = max(blocks, key=lambda b: b.length)
        pillars = [b for b in blocks if b is not plank]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # All pillars are identical, so we use the height of the first one.
        pillar_top = pillars[0].top

    # Define target coordinates for the bridge components.
    # Robot reach is roughly 12-25 cm. We pick positions centered around 18 cm.
    # Distance between pillars D = 0.08m (8 cm).
    # Plank length L is 12-14 cm. Pillar width w is 2.6-3.0 cm.
    # Gap = D - w = 8 - 3 = 5 cm (meets >= 4 cm requirement).
    # Span = D + w = 8 + 3 = 11 cm (fits within min L = 12 cm).
    P1_target = (0.14, 0.05)
    P2_target = (0.22, 0.05)
    C_target = (0.18, 0.05) # Midpoint between P1 and P2
    
    # Move Pillar 1 to its target position.
    # Since pillars start standing, we use place_at(z=0) to maintain their standing orientation.
    with step(r, 'move_pillar_1') as s:
        dest1 = place_at(P1_target, z=0.0)
        held1, why1 = pick_for(r, pillars[0], dest1)
        if held1 is None:
            return s.fail(why1)
        why_put1 = put(r, held1, dest1)
        if why_put1:
            return s.fail(why_put1)
            
    # Move Pillar 2 to its target position.
    with step(r, 'move_pillar_2') as s:
        dest2 = place_at(P2_target, z=0.0)
        held2, why2 = pick_for(r, pillars[1], dest2)
        if held2 is None:
            return s.fail(why2)
        why_put2 = put(r, held2, dest2)
        if why_put2:
            return s.fail(why_put2)
            
    # Place the plank across the two pillars.
    # Target z is the top of the pillars. 
    # Target orientation: plank's long axis ('axis') aligned with the line connecting pillars (azimuth 0.0).
    with step(r, 'place_plank') as s:
        dest_plank = place_at(C_target, z=pillar_top, orient=('axis', 0.0))
        held_p, why_p = pick_for(r, plank, dest_plank)
        if held_p is None:
            return s.fail(why_p)
        why_put_p = put(r, held_p, dest_plank)
        if why_put_p:
            return s.fail(why_put_p)
            
    return None

