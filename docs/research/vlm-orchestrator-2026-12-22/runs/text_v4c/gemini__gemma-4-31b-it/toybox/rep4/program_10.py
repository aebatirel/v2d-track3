from lib4 import *
import numpy
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Plan:
    1. Identify the lid, box, and toy block.
    2. Remove the lid and place it safely aside.
    3. Put the toy block into the box using a compliant descent.
    4. Replace the lid on the box, aligned and compliant.
    """

    def identify_scene(sc):
        """Helper to distinguish between box, toy block, and lid."""
        # The box is either a 'tray' or the largest 'block'.
        box = sc.find('tray')
        all_blocks = sc.all('block')
        if box is None and all_blocks:
            box = max(all_blocks, key=lambda b: b.radius)
            
        # The toy block is the smallest 'block' that is not the box.
        toy_block = None
        if all_blocks:
            candidates = [b for b in all_blocks if b is not box]
            if candidates:
                toy_block = min(candidates, key=lambda b: b.radius)
        
        # The lid is either 'lid' or a 'block' that is not the box or the toy block.
        lid = sc.find('lid')
        if lid is None and all_blocks:
            candidates = [b for b in all_blocks if b is not box and b is not toy_block]
            if candidates:
                # Lid is significantly larger than the toy block.
                lid = max(candidates, key=lambda b: b.radius)
                
        return box, toy_block, lid

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        box, toy_block, lid = identify_scene(sc)
        
        if lid is None:
            return s.fail('perception')

        # Place lid far aside to avoid interfering with block perception or movements.
        # Increase clear_r to ensure it doesn't land on the toy block.
        place_lid_aside = None
        for d in [0.15, 0.12, 0.10]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.05)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            # Safe fallback position
            place_lid_aside = place_at([0.15, 0.1], z=0.0, hover=0.05)
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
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
        # Use place_in if it's a tray, otherwise a precise place_at.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # Box seen as block. z=0.004 is floor.
            # Hover height must clear walls (~4.8cm).
            dest_block = place_at(box.center, z=0.004, hover=0.06, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, dest_block, retries=3)
        if held_block is None:
            return s.fail(why)
            
        # Compliant descent to avoid dragging the box.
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
        
        # Lid alignment: the square lid must align with the box to fit the skirt.
        # depth=0.007: the skirt is 7mm deep.
        # gap=0.0: lid plate underside rests on the box rim.
        place_lid_on = place_on(
            box, 
            lid, 
            depth=0.007, 
            gap=0.0, 
            orient=('axis', box.az), 
            descent_speed=0.005
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliance to allow the skirt to seat into the box opening.
        # A longer wait ensures the lid is fully seated.
        why = put(r, held_lid, place_lid_on, wait=0.6, compliant=True)
        if why:
            return s.fail(why)

    return None
