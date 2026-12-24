from lib4 import *
import numpy
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Plan:
    1. Identify lid, box, and toy block.
    2. Remove lid and place it far aside to avoid occluding the toy block.
    3. Pick toy block and put it into the box using a compliant descent.
    4. Pick lid and replace it on the box, aligned and compliant.
    """

    def identify_scene(sc):
        """Helper to distinguish between box, toy block, and lid."""
        lid = sc.find('lid')
        box = sc.find('tray')
        all_blocks = sc.all('block')
        
        # If box not found as tray, find the largest block that isn't the lid
        if box is None:
            candidates = [b for b in all_blocks if b is not lid]
            if candidates:
                box = max(candidates, key=lambda b: b.radius)
        
        # Toy block is the smallest block that isn't the box or lid
        toy_block = None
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

        # Place lid far aside to ensure it doesn't cover the toy block.
        # A larger dist and clear_r prevent placing it on top of the toy block.
        place_lid_aside = None
        for d in [0.20, 0.15, 0.10]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.10)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            # Safe fallback position far from the center
            place_lid_aside = place_at([0.2, 0.2], z=0.0, hover=0.08)
            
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
            return s.fail('perception')
        
        # Target inside the box. 
        # If it's a tray, use place_in; otherwise a high hover to avoid dragging.
        if box.kind == 'tray':
            # floor=0.004 is typical for toy box floor
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # Box seen as a block. Hover height must clear walls (~5cm) + block height (~2.5cm).
            dest_block = place_at(box.center, z=0.004, hover=0.10, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, dest_block, at='mid', retries=3)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True to slide into the box without pushing it.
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
            descent_speed=0.005
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on, at='top', retries=3)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliance and a longer wait to ensure the skirt seats properly into the box.
        why = put(r, held_lid, place_lid_on, wait=0.6, compliant=True)
        if why:
            return s.fail(why)

    return None

