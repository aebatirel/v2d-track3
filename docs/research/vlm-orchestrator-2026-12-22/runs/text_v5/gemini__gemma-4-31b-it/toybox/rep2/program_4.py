from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Take the lid off the toy box by its knob.
    2. Put the toy block from the table into the box.
    3. Put the lid back on, ensuring it is aligned with the box.
    """

    # --- Phase 1: Remove Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Identify the toy block early if possible (it's the small block)
        blocks = sc.all('block')
        toy_block_id = None
        for b in blocks:
            if b.length < 0.04: # Toy block is ~2.5cm
                toy_block_id = b.id
                break
        
        # Place the lid aside to clear the box.
        place_lid_aside = place_aside(r, lid, dist=0.15)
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
        # Look again to find the box and the toy block
        sc = see(r)
        
        # Identify the box: it's either a 'tray' or the largest 'block'
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The box is the largest block (lid is also large, but we look for the one
            # that is NOT at the aside location or just the largest overall).
            # Since the box is ~8cm and toy is ~2.5cm, max length works.
            box = max(blocks, key=lambda b: b.length)
            
        # Identify the toy block: the smallest block
        blocks = sc.all('block')
        toy_block = None
        for b in blocks:
            if b.length < 0.04:
                toy_block = b
                break
        
        if toy_block is None or box is None:
            return s.fail('perception')

        # The block goes to the bottom of the box. 
        # Box floor is 4mm.
        # To avoid 'unreachable' (seen in previous tests), we use a lower hover.
        # box.top is ~4cm. hover = box.top + 0.02 is ~6cm, which is reachable.
        place_block = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.02, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        held_block, why = pick_for(r, toy_block, place_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, place_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        # Refresh perception
        sc = see(r)
        lid = sc.find('lid')
        
        # Find box again
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The box is the largest block that isn't the toy block
            # (the lid might be seen as a block now that it's flat).
            # We'll filter out blocks smaller than 5cm and take the largest.
            candidates = [b for b in blocks if b.length > 0.05]
            if not candidates:
                return s.fail('perception')
            box = max(candidates, key=lambda b: b.length)
        
        if lid is None or box is None:
            # If 'lid' kind is not seen, the lid might be a 'block' now.
            # Try to find the block that is NOT the box and NOT the toy.
            blocks = sc.all('block')
            lid_cand = None
            for b in blocks:
                if b.id != box.id and b.length > 0.05:
                    lid_cand = b
                    break
            lid = lid_cand

        if lid is None or box is None:
            return s.fail('perception')
        
        # The lid has a skirt 7mm deep.
        # depth=0.007 means the plate is 7mm above the rim.
        # orient=('axis', box.az) aligns the square faces.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=('axis', box.az)
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True helps the skirt slide in without dragging the box.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
