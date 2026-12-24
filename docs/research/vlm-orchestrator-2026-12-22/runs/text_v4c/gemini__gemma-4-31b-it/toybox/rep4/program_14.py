from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Strategy:
    1. Remove the lid by picking its knob and placing it in a safe, reachable area.
    2. After the lid is removed, identify the box and the toy block.
    3. Pick the toy block and place it into the box using a compliant descent to avoid moving the box.
    4. Pick the lid and place it back on the box, aligning it with the box's azimuth.
    """
    
    # Constants for the scene
    S_BOX_FLOOR = 0.004
    S_LID_SKIRT_DEPTH = 0.007
    S_PLATE_THICKNESS = 0.004

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')

        # Use place_aside to find a reachable spot for the lid.
        # This prevents 'later_unreachable' errors by letting the library find a valid target.
        place_lid_aside = place_aside(r, lid, dist=0.15)
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by its knob.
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
        
        # Now that the lid is removed, the box should be visible.
        # Box is likely 'tray' or the largest 'block'.
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            if all_blocks:
                box = max(all_blocks, key=lambda b: b.radius)
        
        if box is None:
            return s.fail('perception')
            
        # Toy is the smallest block that isn't the box.
        toy = None
        all_blocks = sc.all('block')
        candidates = [b for b in all_blocks if b is not box]
        if candidates:
            toy = min(candidates, key=lambda b: b.radius)
        
        if toy is None:
            return s.fail('perception')
        
        # The target is the center of the box. 
        # We use a high hover and compliant descent to avoid pushing the box.
        dest_block = place_at(box.center, z=S_BOX_FLOOR, hover=0.12, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy, dest_block, at='mid', retries=2)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True to slide the block in without dragging the box.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            if all_blocks:
                # Find the box again (likely the largest block)
                box = max(all_blocks, key=lambda b: b.radius)
        
        lid = sc.find('lid')
        if lid is None or box is None:
            return s.fail('perception')
        
        # The lid must align with the box's azimuth to seat the skirt.
        # Reference point (underside of plate) goes to box.top (the rim).
        # depth is the skirt length.
        place_lid_on = place_at(
            box.center, 
            z=box.top, 
            orient=('axis', box.az), 
            depth=S_LID_SKIRT_DEPTH, 
            descent_speed=0.01,
            hover=box.top + 0.05
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on, at='top', retries=2)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliance and a slight wait to ensure the skirt seats correctly.
        why = put(r, held_lid, place_lid_on, wait=0.4, compliant=True)
        if why:
            return s.fail(why)

    return None
