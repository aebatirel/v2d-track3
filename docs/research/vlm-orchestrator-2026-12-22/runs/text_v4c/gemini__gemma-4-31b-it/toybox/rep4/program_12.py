from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Plan:
    1. Remove lid by picking its knob and place it in a reachable area.
    2. Identify the box and the toy block.
    3. Pick the toy block and place it inside the box using a compliant descent.
    4. Pick the lid and place it back on the box, aligning the square lid with the box.
    """

    def identify_scene(sc):
        """
        Identify box, block, and lid.
        At start, the box is under the lid, so only the 'lid' (combo) and 'block' (toy) are seen.
        After lid removal, the box should be seen as a 'tray' or 'block'.
        """
        lid = sc.find('lid')
        # The box might be identified as a 'tray' or 'block'.
        box = sc.find('tray')
        if box is None:
            # Find the largest block that isn't the lid.
            all_blocks = sc.all('block')
            candidates = [b for b in all_blocks if b is not lid]
            if candidates:
                box = max(candidates, key=lambda b: b.radius)
        
        # Toy block is the smallest block that isn't the box or lid.
        toy_block = None
        all_blocks = sc.all('block')
        candidates = [b for b in all_blocks if b is not box and b is not lid]
        if candidates:
            toy_block = min(candidates, key=lambda b: b.radius)
            
        return box, toy_block, lid

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        box, toy_block, lid = identify_scene(sc)
        
        if lid is None:
            return s.fail('perception')

        # The lid is at roughly 16-20cm. place_aside may fail if the distance 
        # puts the target outside the reachable 12-25cm range.
        # We try a few distances and a smaller clear_r.
        place_lid_aside = None
        for d in [0.10, 0.08, 0.12]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.05)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            # Fallback: keep the same radius, rotate azimuth by 90 degrees.
            # This ensures the distance from the base remains constant (reachable).
            cx, cy = lid.center
            rad = math.sqrt(cx**2 + cy**2)
            az = math.atan2(cy, cx)
            target_xy = [rad * math.cos(az + math.pi/2), rad * math.sin(az + math.pi/2)]
            place_lid_aside = place_at(target_xy, z=0.0, hover=0.08)
            
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, place_lid_aside, at='top')
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put Toy Block in Box ---
    with step(r, 'put_block_in_box') as s:
        r.home()
        sc = see(r)
        box, toy_block, lid = identify_scene(sc)
        
        if box is None or toy_block is None:
            # If box is not found, the first 'lid' center is a good proxy for the box center.
            return s.fail('perception')
        
        # Target inside the box.
        if box.kind == 'tray':
            # The box floor is 4mm.
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # Box seen as a block. Hover height must clear walls (~5cm) + block height (~2.5cm).
            dest_block = place_at(box.center, z=0.004, hover=0.10, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, dest_block, at='mid', retries=3)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True and slow speed to avoid moving the box.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        box, toy_block, lid = identify_scene(sc)
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # The square lid must align with the box to fit the skirt.
        # depth=0.007: the skirt is 7mm deep.
        # orient=('axis', box.az) aligns the square lid axis with the box axis.
        place_lid_on = place_on(
            box, 
            lid, 
            depth=0.007, 
            gap=0.0, 
            orient=('axis', box.az), 
            descent_speed=0.01
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on, at='top', retries=3)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliance and a slow descent to ensure the skirt seats properly.
        why = put(r, held_lid, place_lid_on, wait=0.5, compliant=True)
        if why:
            return s.fail(why)

    return None

