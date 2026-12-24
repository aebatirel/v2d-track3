from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Strategy:
    1. Remove the lid by picking its knob and placing it in a safe area.
    2. Identify the box (largest block/tray) and the toy block (smallest block).
    3. Place the toy block inside the box using a compliant descent to avoid dragging the box.
    4. Place the lid back on the box, aligned with the box's azimuth to seat the skirt.
    """
    
    # Constants from task description
    S_BOX_FLOOR = 0.004        # Floor thickness (z-height of block's underside)
    S_LID_SKIRT_DEPTH = 0.007  # Depth of the lid's flange
    
    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')

        # Find a reachable spot to set the lid down.
        place_lid_aside = place_aside(r, lid, dist=0.15)
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by its knob (at the top).
        held_lid, why = pick_for(r, lid, place_lid_aside, at='top', retries=2)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put Toy Block in Box ---
    with step(r, 'put_block_in_box') as s:
        r.home()
        sc = see(r)
        
        # The box is likely a 'block' (square, 7-8cm) or a 'tray'.
        # It is the largest such object.
        box = None
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        
        candidates = all_blocks + ([tray] if tray else [])
        if not candidates:
            return s.fail('perception')
        
        box = max(candidates, key=lambda b: b.radius)
        
        # The toy is the smallest 'block' that is not the box.
        toy = None
        toy_candidates = [b for b in all_blocks if b is not box]
        if toy_candidates:
            toy = min(toy_candidates, key=lambda b: b.radius)
        elif tray: # if box was a tray, all blocks might be toy candidates
            toy_candidates = all_blocks
            if toy_candidates:
                toy = min(toy_candidates, key=lambda b: b.radius)
        
        if toy is None:
            return s.fail('perception')
        
        # Target is the box center. reference point (underside) at S_BOX_FLOOR.
        # High hover and low descent speed to prevent dragging the box.
        dest_block = place_at(box.center, z=S_BOX_FLOOR, hover=0.12, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy, dest_block, at='mid', retries=2)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True to slide the block in without moving the box.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # Re-identify box and lid.
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        candidates = all_blocks + ([tray] if tray else [])
        if not candidates:
            return s.fail('perception')
        box = max(candidates, key=lambda b: b.radius)
        
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The lid must align with the box's azimuth (axis) to seat the skirt correctly.
        # place_on puts the reference point (plate underside) on base.top.
        # depth=S_LID_SKIRT_DEPTH accounts for the flange during the carry.
        place_lid_on = place_on(
            box, 
            lid, 
            depth=S_LID_SKIRT_DEPTH, 
            orient=('axis', box.az), 
            descent_speed=0.01,
            clear_over=0.02
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on, at='top', retries=2)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliance to ensure the skirt seats without shifting the box.
        why = put(r, held_lid, place_lid_on, wait=0.4, compliant=True)
        if why:
            return s.fail(why)

    return None
