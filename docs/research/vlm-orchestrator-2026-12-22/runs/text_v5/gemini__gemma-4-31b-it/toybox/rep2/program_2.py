from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Take the lid off the toy box by its knob.
    2. Put the toy block from the table into the box.
    3. Put the lid back on, ensuring it is aligned with the box.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The lid is explicitly typed as 'lid'
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box could be seen as a 'tray' if it's short (< 4.5cm), 
        # otherwise it's the largest 'block'.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # Sort by length to separate the toy block (small) from the box (large).
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
        
        # The toy block is the 'block' that isn't the box.
        toy_block = sc.find('block', exclude=[box])
        if toy_block is None:
            return s.fail('perception')
            
        # The box must have a 'box' record for the lid's alignment (yaw).
        # Trays are always rectangular/round, but let's ensure the record exists.
        if box.box is None:
            return s.fail('perception')

    # --- Phase 2: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        # Use a different variable name to avoid shadowing the library function.
        place_lid_aside = place_aside(r, lid, dist=0.15)
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the Block in the Box ---
    with step(r, 'block_in_box') as s:
        # The block needs to go to the bottom of the box. 
        # The box floor is approx 4mm thick.
        # Hover must be well above the box's rim (box.top) to avoid dragging it.
        place_block = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.05, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        held_block, why = pick_for(r, toy_block, place_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, place_block)
        if why:
            return s.fail(why)

    # --- Phase 4: Put the Lid Back ---
    with step(r, 'replace_lid') as s:
        # Refresh perception to get the current positions.
        sc = see(r)
        lid = sc.get(lid)
        box = sc.get(box)
        if lid is None or box is None:
            return s.fail('perception')
        
        # The lid has a skirt (7mm deep). set depth=0.007 to keep the 
        # skirt above the rim during the approach carry.
        # We align the lid's square faces with the box's square faces.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=('faces', box.box.yaw)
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
