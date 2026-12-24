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
        
        # The toy block is the small cube on the table.
        # We need to know its position to avoid placing the lid on it.
        toy_block_initial = sc.find('block')
        
        # place_aside is used to find a reachable spot for the lid.
        # A smaller dist (0.1m) is used to ensure the target is within the robot's 
        # 25cm workspace, as the box is already 16-20cm from the base.
        place_lid_aside = place_aside(r, lid, dist=0.1, scene=sc, clear_r=0.05)
        if place_lid_aside is None:
            # Fallback to an even smaller distance if 10cm is not possible.
            place_lid_aside = place_aside(r, lid, dist=0.07, scene=sc, clear_r=0.05)
            if place_lid_aside is None:
                return s.fail('unreachable')
            
        # Pick the lid by the knob. pick_for chooses a grasp that accommodates 
        # the destination (place_lid_aside).
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        sc = see(r)
        
        # Once the lid is removed, the open box should be seen as a 'tray'.
        box = sc.find('tray')
        if box is None:
            # Fallback: if not a tray, it's the largest block remaining.
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # Sort by size to find the box (approx 8cm) vs the toy (approx 2.5cm).
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            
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
        # The floor is 4mm thick, so we set floor=0.004.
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
        
        # Find the lid again. It was placed aside, and might be seen as 'lid' or 'block'.
        lid = sc.find('lid')
        if lid is None:
            # Find the block that is not the box and not the toy block.
            # The lid is approx 8cm.
            blocks = sc.all('block')
            # The box is the tray.
            box = sc.find('tray')
            if box is None:
                # If box is still a block, the lid is the other large block.
                large_blocks = [b for b in blocks if b.length > 0.06]
                if len(large_blocks) < 2:
                    return s.fail('perception')
                # Use distance from the original box location or just indices.
                # Usually the lid is further away (placed aside).
                lid = large_blocks[0]
                box = large_blocks[1]
            else:
                # Box is tray, lid is the large block.
                lid_cands = [b for b in blocks if b.length > 0.06]
                if not lid_cands:
                    return s.fail('perception')
                lid = lid_cands[0]
        
        # Final check for the box to get its orientation.
        box = sc.find('tray')
        if box is None:
            # Re-identify box from the block search if necessary.
            blocks = sc.all('block')
            large_blocks = [b for b in blocks if b.length > 0.06]
            for lb in large_blocks:
                if lb.id != lid.id:
                    box = lb
                    break
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # Alignment is crucial: the lid's skirt must fit into the box opening.
        # The lid's plate is 4mm thick; the skirt is 7mm deep. 
        # depth=0.007 places the plate's underside on the rim.
        # We align the square lid faces with the square box faces using box.box.yaw.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=('faces', box.box.yaw)
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True allows the lid to slide into the opening via its lead-in
        # without pushing the box across the table.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

