from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Process:
    1. Remove the lid from the box and place it aside.
    2. Place the toy block into the box.
    3. Replace the lid on the box, ensuring it is aligned and level.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        if lid is None:
            return s.fail('perception')
        
        # Save lid center to identify the box later
        box_center_guess = lid.center
        
        # Use a shorter distance for place_aside (0.1m instead of 0.2m)
        # as the arm's reach is limited (12-25cm), and the box is already at 16-20cm.
        place_lid_aside = place_aside(r, lid, dist=0.1, scene=sc, clear_r=0.05)
        if place_lid_aside is None:
            # If 0.1m fails, try a smaller distance
            place_lid_aside = place_aside(r, lid, dist=0.07, scene=sc, clear_r=0.05)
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
        
        # The box is now visible. It might be categorized as a 'tray' (if top < 4.5cm) 
        # or a 'block' (if top >= 4.5cm).
        box = sc.find('tray')
        if box is None:
            # Find the largest block near the original lid position
            blocks = sc.all('block')
            if blocks:
                # The toy block is small (~2.5cm), the box is large (~8cm)
                box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        
        # Now find the toy block (the smaller block)
        blocks = sc.all('block')
        toy_block = None
        if blocks:
            # Filter out the identified box
            candidates = [b for b in blocks if b != box]
            if not candidates:
                # If only one block was seen, it's likely the toy block (and box was a tray)
                candidates = blocks
            # The toy block is the smallest remaining block
            toy_block = min(candidates, key=lambda b: b.radius if b.radius else 0)
        
        if box is None or toy_block is None:
            return s.fail('perception')
        
        # Plan placement: use place_in if box is a tray, otherwise use place_at
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # Box floor is 4mm thick.
            dest_block = place_at(box.center, z=0.004, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        # compliant=True prevents dragging the box if the descent is slightly off
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the lid (now aside) and the box
        lid = sc.find('lid')
        if lid is None:
            # In some cases the lid might be seen as a block or tray when lying flat
            all_others = sc.all('block') + sc.all('tray')
            # The lid is large (~8cm) and far from the box
            candidates = [p for p in all_others if p.center != box.center]
            if candidates:
                lid = max(candidates, key=lambda p: p.radius if p.radius else 0)
        
        # The box was identified in the previous step, but let's re-verify
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if blocks:
                # The box is the largest block (excluding the lid if it was categorized as a block)
                # But safer to search near the known box_center_guess
                box = sc.find('block', near=box_center_guess, within=0.05)
            
        if box is None or lid is None:
            return s.fail('perception')
        
        # Lid replacement:
        # - depth=0.007 for the 7mm skirt.
        # - gap=0.0 means the plate underside sits on the rim.
        # - orient=('axis', box.az) aligns the square lid with the square box.
        # - Very low descent speed and compliance to ensure the skirt slides in without moving the box.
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
            
        # Use wait=0.5 and compliant=True for a secure, non-dragging fit
        why = put(r, held_lid, place_lid_on, wait=0.5, compliant=True)
        if why:
            return s.fail(why)

    return None
