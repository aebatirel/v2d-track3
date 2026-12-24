from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Take the lid off the toy box by its knob.
    2. Put the toy block from the table into the box.
    3. Put the lid back on the box, ensuring it is aligned.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # The lid is explicitly typed as 'lid'
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box is a square block. The lid rests on it.
        # In a stack, lid.on is the box. Otherwise, the box is the largest block.
        box = lid.on
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # Box is 7.2-8.2cm, toy block is 2.2-2.7cm.
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
        
        # The toy block is the other 'block' part.
        toy_block = sc.find('block', exclude=[box])
        if toy_block is None:
            return s.fail('perception')
            
        # Ensure the box is actually a block with a box record for orientation
        if box.box is None:
            return s.fail('perception')

    # --- Phase 2: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        # Place the lid aside on the table.
        place_aside = place_aside(r, lid, dist=0.15)
        if place_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_aside)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the Block in the Box ---
    with step(r, 'block_in_box') as s:
        # Since the box is seen as a 'block' (too small for 'tray'), 
        # we use place_at. The block is placed at the box center.
        # z=0.004 accounts for the floor thickness of the box.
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
        # Refresh perception to find the lid's new position.
        sc = see(r)
        lid = sc.get(lid)
        if lid is None:
            return s.fail('perception')
        
        # The box might have shifted slightly; refresh it too.
        box = sc.get(box)
        if box is None:
            return s.fail('perception')

        # The lid has a skirt (7mm deep). We use depth=0.007 so the 
        # carry keeps the bottom of the skirt above the box rim.
        # We align the lid's faces with the box's faces.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=('faces', box.box.yaw)
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant=True to help the skirt slide into the box opening.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
