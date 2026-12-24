from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Take the lid off the toy box by its knob.
    2. Put the toy block from the table into the box.
    3. Put the lid back on, ensuring it is aligned with the box.
    """

    # --- Phase 1: Initial Perception and Remove Lid ---
    # In the initial look, the box is covered by the lid and might not be identified 
    # as a separate part. We remove the lid first to reveal the box.
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Identify the toy block (the only small block on the table).
        toy_block = sc.find('block')
        if toy_block is None:
            # If no block is seen, we might have missed it; try all blocks.
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            toy_block = blocks[0]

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

    # --- Phase 2: Identify Box and Place Block ---
    with step(r, 'block_in_box') as s:
        # Look again now that the lid is removed.
        sc = see(r)
        
        # The box is the largest block (or a tray).
        # We find the block that is NOT the toy block.
        blocks = sc.all('block')
        box = sc.find('tray')
        if box is None:
            if len(blocks) < 1:
                return s.fail('perception')
            # Sort by length to ensure the largest is the box.
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            # The smallest block is the toy block.
            toy_block = blocks[-1]
        else:
            toy_block = sc.find('block')
            if toy_block is None:
                return s.fail('perception')

        # The block needs to go to the bottom of the box.
        # Box floor is approx 4mm.
        # Use a hover height well above the rim (box.top) to avoid dragging it.
        # clear=[...] ensures the carry path avoids the box.
        place_block = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.06, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        held_block, why = pick_for(r, toy_block, place_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, place_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the Lid Back ---
    with step(r, 'replace_lid') as s:
        # Refresh perception to get the current positions of the lid and box.
        sc = see(r)
        lid = sc.find('lid')
        # Recapture the box (the largest block).
        blocks = sc.all('block')
        box = sc.find('tray')
        if box is None:
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # The lid has a skirt (7mm deep). 
        # Setting depth=0.007 keeps the plate's underside 7mm above the rim,
        # meaning the bottom of the skirt is at the rim level.
        # Since both the lid and box are square, aligning their long axes ('axis')
        # will align their sides.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=('axis', box.az)
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True allows the skirt to slide into the box opening 
        # if there's a slight misalignment, preventing the box from moving.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

