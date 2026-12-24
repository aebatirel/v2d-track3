from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob.
    2. Place the toy block inside the box.
    3. Put the lid back on, aligned with the box.
    """
    
    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The box is the larger of the two 'block' parts (box vs toy block)
        blocks = sc.all('block')
        if not lid or len(blocks) < 1:
            return s.fail('perception')
        
        box = blocks[0] # Largest block is the box
        
        # Place lid aside to clear the opening
        # dist=0.15m should be safe and reachable
        dest_lid_aside = place_aside(r, lid, dist=0.15)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the toy block into the box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        # Re-identify to get latest positions
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # The box is still the largest, the toy block is the smaller one
        box = blocks[0]
        toy_block = blocks[1]
        
        # Find the opening of the box
        openings_list = openings(box)
        if not openings_list:
            # If no opening is found, the box might be seen as a tray
            # (though based on dimensions it should be a block)
            return s.fail('perception')
        
        opening = openings_list[0] # Largest opening
        
        # Use place_in_opening for a precise drop into the box
        # depth=0.02m is enough to ensure it clears the rim and falls in
        dest_block = place_in_opening(box, opening, toy_block, depth=0.02)
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the lid back on ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        box = sc.find('block') # Largest block is the box
        if not lid or not box:
            return s.fail('perception')
        
        # The lid must be aligned with the box's sides to sit on the rim.
        # Since the lid is square, align its long axis (which is any side)
        # with the box's principal axis (box.box.yaw).
        # We use ('axis', box.box.yaw) because 'faces' is for blocks.
        dest_lid_back = place_on(box, lid, orient=('axis', box.box.yaw))
        
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # We use compliant=True to allow the lid's skirt to slide into the 
        # lead-in of the box opening if there's a small misalignment.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

