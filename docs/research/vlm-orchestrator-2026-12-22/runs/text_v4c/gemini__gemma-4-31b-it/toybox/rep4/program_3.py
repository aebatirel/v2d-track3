from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    The process:
    1. Identify the lid (on the box) and the toy block.
    2. Remove the lid and place it aside, ensuring it doesn't cover the toy block.
    3. Identify the box (now visible) and the toy block.
    4. Place the toy block into the box.
    5. Replace the lid on the box, ensuring it is aligned and level.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        toy_block = sc.find('block')
        
        if lid is None:
            return s.fail('perception')
        
        # Record the center of the lid to find the box later.
        box_center_guess = lid.center
        
        # Place the lid aside. Use clear_r to avoid covering the toy block.
        # Increase distance to be safe.
        place_lid_aside = place_aside(r, lid, dist=0.2, scene=sc, clear_r=0.05)
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put Toy Block in Box ---
    with step(r, 'put_block_in_box') as s:
        sc = see(r)
        
        # The box is now visible. It should be near the original lid center.
        # It's likely a 'block' or 'tray'.
        box = sc.find('block', near=box_center_guess, within=0.05)
        if box is None:
            box = sc.find('tray', near=box_center_guess, within=0.05)
            
        # The toy block is the smallest 'block' in the scene.
        blocks = sc.all('block')
        toy_block = None
        if blocks:
            # Filter out the box if it's in the block list.
            candidates = [b for b in blocks if b != box]
            if not candidates: # Only one block seen, it might be the toy block.
                candidates = blocks
            # The toy block is significantly smaller than the box (~2.5cm vs ~8cm).
            toy_block = min(candidates, key=lambda b: b.radius if b.radius else 0)
        
        if box is None or toy_block is None:
            return s.fail('perception')
        
        # Place the toy block in the box.
        # Reference point of block is its underside. 
        # Box floor is 4mm thick.
        place_block_in = place_at(box.center, z=0.004, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, place_block_in)
        if held_block is None:
            return s.fail(why)
            
        # compliant=True prevents dragging the box if alignment is slightly off.
        why = put(r, held_block, place_block_in, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the lid and box again.
        # The lid might be categorized as 'lid', 'tray', or 'block' after being put aside.
        lid = sc.find('lid')
        if lid is None:
            # Try finding the lid by excluding the box.
            all_blocks = sc.all('block') + sc.all('tray')
            candidates = [p for p in all_blocks if p.center != box.center]
            if candidates:
                # The lid is larger than the toy block (~8cm vs ~2.5cm).
                lid = max(candidates, key=lambda p: p.radius if p.radius else 0)
                
        box = sc.find('block', near=box_center_guess, within=0.05)
        if box is None:
            box = sc.find('tray', near=box_center_guess, within=0.05)
            
        if box is None or lid is None:
            return s.fail('perception')
        
        # Lid alignment:
        # - depth=0.007 for the 7mm skirt.
        # - orient=('axis', box.az) to align the square lid with the square box.
        # - Low descent speed and compliant=True are critical to slide the skirt in.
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
            
        why = put(r, held_lid, place_lid_on, wait=0.5, compliant=True)
        if why:
            return s.fail(why)

    return None

