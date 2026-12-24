from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and put it aside.
    2. Put the toy block into the box.
    3. Put the lid back on, lined up with the box.
    """
    
    # Step 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # The box is likely a tray (open container, low).
        # If not, we'll search for a block that is larger than the toy block.
        box = sc.find('tray')
        lid = sc.find('lid')
        block = sc.find('block')
        
        if box is None:
            # fallback: find the largest block (likely the box)
            blocks = sc.all('block')
            if len(blocks) >= 2:
                # Sort by area of top face
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                box = blocks[0]
                block = blocks[1]
            else:
                return s.fail('perception')
        
        if lid is None or block is None:
            return s.fail('perception')
            
    # Step 2: Remove the lid
    with step(r, 'remove_lid') as s:
        # Place the lid aside to clear the way.
        lid_aside_place = place_aside(r, lid, dist=0.15)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # Step 3: Put the toy block into the box
    with step(r, 'put_block_in') as s:
        # Use place_in for the container.
        # If the box was found as a 'block' instead of a 'tray', place_in will raise ValueError.
        try:
            # Toy box floor is 4mm thick.
            block_dest = place_in(box, block, floor=0.004)
        except (ValueError, TypeError):
            # Fallback if box is not a tray/cup: place at box's center inside the rim.
            block_dest = place_at(box.center, z=0.004, hover=0.06)
            
        held_block, why = pick_for(r, block, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # Step 4: Put the lid back on the box
    with step(r, 'replace_lid') as s:
        # We need to re-see the lid now that it has been moved.
        sc_new = see(r)
        lid_now = sc_new.get(lid)
        if lid_now is None:
            return s.fail('perception')
            
        # The lid must be lined up with the box.
        # 'faces' aligns a square part's sides with the given azimuth.
        # box.az is the azimuth of the box's long axis.
        lid_on_place = place_on(box, lid_now, orient=('faces', box.az))
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Put lid back. Set compliant=True to help it slide into the skirt without dragging the box.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

