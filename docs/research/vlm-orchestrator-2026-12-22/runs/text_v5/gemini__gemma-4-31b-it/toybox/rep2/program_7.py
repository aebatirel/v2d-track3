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
            # If not seen as 'lid', it might be 'block' (though unlikely at the start)
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The lid is the largest part sitting on the box
            blocks.sort(key=lambda b: b.length, reverse=True)
            lid = blocks[0]
        
        if lid is None:
            return s.fail('perception')

        # Find a reachable spot to place the lid.
        # The box is 16-20cm from base. Workspace is 12-25cm.
        # We try a few distances to find a reachable spot.
        place_lid_aside = None
        for d in [0.12, 0.08, 0.05, 0.15]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.05)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        sc = see(r)
        
        # Identify the box: it's the large container/block remaining.
        # It might be a 'tray' or a 'block'.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The box is the largest remaining block (~8cm).
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            
        # Identify the toy block: the smallest block (~2.5cm).
        blocks = sc.all('block')
        toy_block = None
        # Exclude the box if it was identified as a block.
        candidates = [b for b in blocks if b.id != box.id]
        if not candidates:
            return s.fail('perception')
        # The toy block is the smallest one.
        candidates.sort(key=lambda b: b.length)
        toy_block = candidates[0]
        
        if toy_block is None or box is None:
            return s.fail('perception')

        # Target for the toy block.
        # The box is 4-4.8cm tall; the floor is 4mm thick.
        # place_in requires a 'tray' or 'cup'. If box is 'block', we use place_at.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # Use place_at for blocks to avoid ValueError.
            dest_block = place_at(box.center, z=0.004)
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the box and lid again.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            
        # The lid is the other large block/lid.
        lid = sc.find('lid')
        if lid is None:
            blocks = sc.all('block')
            # Lid is ~8.6cm, Box is ~8.2cm, Toy is ~2.5cm.
            lid_cands = [b for b in blocks if b.id != box.id and b.length > 0.06]
            if not lid_cands:
                return s.fail('perception')
            lid = lid_cands[0]
            
        if lid is None or box is None:
            return s.fail('perception')
        
        # Ensure the box has a box record for alignment.
        if box.box is None:
            return s.fail('perception')

        # The lid's skirt is 7mm deep. To place the plate on the rim, depth=0.007.
        # We align the lid faces with the box faces.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=('faces', box.box.yaw)
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant=True to let the lid slide into the box opening 
        # without dragging the box.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
