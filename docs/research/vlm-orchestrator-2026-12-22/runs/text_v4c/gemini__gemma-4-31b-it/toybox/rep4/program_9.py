from lib4 import *
import numpy
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Process:
    1. Remove the lid and place it far aside to avoid perception merging.
    2. Identify the toy block and the box.
    3. Place the toy block into the box using a compliant descent to avoid dragging.
    4. Replace the lid on the box, ensuring alignment and using compliance to seat the skirt.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: lid is the tallest block if seen as a block
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            lid = max(blocks, key=lambda b: b.top)
        
        if lid is None:
            return s.fail('perception')

        # Try multiple distances to find a reachable and clear spot.
        # We use a smaller clear_r to be less restrictive.
        place_lid_aside = None
        for d in [0.15, 0.12, 0.10, 0.08]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.02)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            # Last resort: try a fixed coordinate if place_aside fails
            place_lid_aside = place_at([0.1, 0.15], z=0.0, hover=0.05)
            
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
        
        # Identify the box and the toy block.
        # Box is usually 'tray' or the largest 'block'.
        tray = sc.find('tray')
        all_blocks = sc.all('block')
        
        if tray:
            box = tray
            # Toy block is the smallest block remaining.
            others = [b for b in all_blocks if b is not tray]
            toy_block = min(others, key=lambda b: b.radius) if others else None
        else:
            if len(all_blocks) < 2:
                return s.fail('perception')
            # The box is the largest block, toy block is the smallest.
            sorted_blocks = sorted(all_blocks, key=lambda b: b.radius, reverse=True)
            box = sorted_blocks[0]
            toy_block = sorted_blocks[-1]
            
        if box is None or toy_block is None:
            return s.fail('perception')
        
        # Target inside the box. 
        # floor=0.004 as per task description.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # The box is a block. Target center, z=0.004. 
            # Hover high to clear walls (~4.8cm).
            dest_block = place_at(box.center, z=0.004, hover=0.08, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, dest_block, retries=3)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True to prevent dragging the box if the block hits the rim.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # Identify lid (could be 'lid' or a 'block' now).
        lid = sc.find('lid')
        if lid is None:
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            # The box is the largest block; the lid is usually the second largest or tallest.
            sorted_by_radius = sorted(all_blocks, key=lambda b: b.radius, reverse=True)
            if len(sorted_by_radius) >= 2:
                # Lid is the tallest of the others.
                lid = max(sorted_by_radius[1:], key=lambda b: b.top)
            else:
                lid = sorted_by_radius[0]
        
        # Re-identify the box.
        tray = sc.find('tray')
        if tray:
            box = tray
        else:
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            box = max(all_blocks, key=lambda b: b.radius)
            
        if lid is None or box is None:
            return s.fail('perception')
        
        # Lid placement:
        # depth=0.007: the skirt is 7mm deep.
        # gap=0.0: lid plate underside rests on the box rim.
        # orient=('axis', box.az): align square lid with box axes.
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
            
        # Use compliance and a longer wait to ensure the skirt slides in and seats properly.
        why = put(r, held_lid, place_lid_on, wait=0.6, compliant=True)
        if why:
            return s.fail(why)

    return None

