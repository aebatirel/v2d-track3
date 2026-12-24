from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside safely.
    2. Put the toy block into the box.
    3. Replace the lid, ensuring it's aligned and doesn't move the box.
    """

    # --- Phase 1: Remove Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # We must find the toy block now to ensure we don't place the lid on top of it.
        # The toy block is a small block (approx 2.5cm).
        toy_block_initial = None
        for b in sc.all('block'):
            if b.length < 0.05:
                toy_block_initial = b
                break
        
        # Place the lid aside. We provide the current scene and a clear_r 
        # to ensure it's not placed on the toy block or near the box.
        place_lid_aside = place_aside(r, lid, dist=0.2, scene=sc, clear_r=0.05)
        if place_lid_aside is None:
            # Fallback if 20cm is too far
            place_lid_aside = place_aside(r, lid, dist=0.15, scene=sc, clear_r=0.05)
            if place_lid_aside is None:
                return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        sc = see(r)
        
        # The box is usually seen as a 'tray' once the lid is removed.
        box = sc.find('tray')
        if box is None:
            # Fallback: find the largest block that is not the lid.
            # The lid is now lying flat, likely seen as a block.
            # The box is ~8cm, the toy is ~2.5cm.
            blocks = sc.all('block')
            large_blocks = [b for b in blocks if b.length > 0.06]
            if not large_blocks:
                return s.fail('perception')
            # The box should be the one closer to the origin than the aside position.
            box = large_blocks[0]
            
        # Identify the toy block: the smallest block.
        blocks = sc.all('block')
        toy_block = None
        for b in blocks:
            if b.length < 0.05:
                toy_block = b
                break
        
        if toy_block is None or box is None:
            return s.fail('perception')

        # Place the block inside the box.
        # Box floor is ~4mm. place_in handles the clear_over automatically.
        place_block = place_in(box, toy_block, floor=0.004)
        
        held_block, why = pick_for(r, toy_block, place_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, place_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the lid again. It might be seen as a 'lid' or a 'block'.
        lid = sc.find('lid')
        if lid is None:
            # Find the large block that is not the box.
            box = sc.find('tray')
            if box is None:
                blocks = sc.all('block')
                large_blocks = [b for b in blocks if b.length > 0.06]
                if len(large_blocks) < 2:
                    return s.fail('perception')
                # One is box, one is lid. The lid was put aside.
                # Let's just find the one furthest from the box center.
                box = large_blocks[0] 
                lid = large_blocks[1]
            else:
                blocks = sc.all('block')
                lid_cands = [b for b in blocks if b.length > 0.06 and b.id != box.id]
                if not lid_cands:
                    return s.fail('perception')
                lid = lid_cands[0]
        
        # Ensure box is identified for the final alignment.
        box = sc.find('tray')
        if box is None:
            # Re-identify box from large blocks if tray not found.
            blocks = sc.all('block')
            large_blocks = [b for b in blocks if b.length > 0.06]
            for lb in large_blocks:
                if lb.id != lid.id:
                    box = lb
                    break
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # The lid has a skirt 7mm deep.
        # depth=0.007 places the plate atop the rim.
        # orient=('axis', box.az) aligns the square lid with the square box.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=('axis', box.az)
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True is critical to let the lid's skirt guide it into the box
        # without pushing/dragging the box across the table.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
