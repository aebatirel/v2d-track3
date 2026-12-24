from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Plan:
    1. See the scene to identify the box, lid, and toy block.
    2. Remove the lid by its knob and place it aside on the table.
    3. Pick the toy block and place it inside the toy box.
    4. Pick the lid and place it back on the box, aligned with the box's axes.
    """
    
    def identify_objects(sc):
        """
        Identifies the box, lid, and toy block from the scene.
        The box is usually the largest container-like object (tray or largest block).
        The toy block is the smallest block.
        """
        lid = sc.find('lid')
        tray = sc.find('tray')
        blocks = sc.all('block')
        
        box = None
        toy_block = None
        
        if tray:
            box = tray
            # The toy block is the smallest block seen
            if blocks:
                toy_block = min(blocks, key=lambda b: b.radius if b.radius else 0)
        elif blocks:
            # Sort blocks by size: largest first (box), smallest last (toy block)
            sorted_blocks = sorted(blocks, key=lambda b: b.radius if b.radius else 0, reverse=True)
            box = sorted_blocks[0]
            if len(sorted_blocks) > 1:
                toy_block = sorted_blocks[-1]
        
        return box, lid, toy_block

    with step(r, 'perception_1') as s:
        sc = see(r)
        box, lid, toy_block = identify_objects(sc)
        if box is None or lid is None or toy_block is None:
            return s.fail('perception')
        s.note(box_kind=box.kind, toy_block_radius=toy_block.radius if toy_block.radius else 'N/A')

    # --- Step 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Place the lid aside. dist=0.15m is usually a safe distance.
        place_lid_aside = place_aside(r, lid, dist=0.15)
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # Re-scan to update positions after moving the lid
    with step(r, 'perception_2') as s:
        sc = see(r)
        box, lid, toy_block = identify_objects(sc)
        if box is None or lid is None or toy_block is None:
            return s.fail('perception')

    # --- Step 2: Put the block in the box ---
    with step(r, 'put_block_in_box') as s:
        # The box floor is 4mm thick.
        place_block_in = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, place_block_in)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, place_block_in)
        if why:
            return s.fail(why)

    # Re-scan to update positions before replacing the lid
    with step(r, 'perception_3') as s:
        sc = see(r)
        box, lid, toy_block = identify_objects(sc)
        if box is None or lid is None:
            return s.fail('perception')

    # --- Step 3: Replace the lid ---
    with step(r, 'replace_lid') as s:
        # The lid is square and the box is square. To align them, 
        # we set the lid's axis to match the box's azimuth.
        # The lid has a skirt 7mm deep, so we set depth=0.007.
        # We use a slow descent speed to avoid pushing the box.
        place_lid_on = place_on(
            box, 
            lid, 
            depth=0.007, 
            gap=0.0, 
            orient=('axis', box.az), 
            descent_speed=0.01
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_on, wait=0.5)
        if why:
            return s.fail(why)

    return None

