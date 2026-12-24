from lib5 import *

def get_parts(sc):
    """
    Identifies the lid, the toy box, and the toy block from a scene.
    The box is a square block (around 7-8 cm), and the toy block is a smaller cube (around 2-3 cm).
    """
    lid = sc.find('lid')
    
    # The box is always the largest block seen. 
    # If the lid is on the box, the box is the part the lid is 'on'.
    blocks = sc.all('block')
    sorted_blocks = sorted(blocks, key=lambda b: b.radius, reverse=True)
    
    box = None
    toy_block = None
    
    if len(sorted_blocks) >= 1:
        box = sorted_blocks[0]
    
    if len(sorted_blocks) >= 2:
        # The second largest block is the toy block.
        toy_block = sorted_blocks[1]
    
    return lid, box, toy_block

def run(r, sk):
    """
    Task: put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Place the toy block into the box.
    3. Put the lid back on, aligned with the box's faces.
    """
    
    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid, box, toy_block = get_parts(sc)
        if lid is None or box is None or toy_block is None:
            return s.fail('perception')

    # --- Phase 2: Remove the Lid ---
    # The lid must be removed first to access the box.
    with step(r, 'remove_lid') as s:
        # Plan a spot for the lid far enough from the box to avoid collisions
        lid_aside = place_aside(r, lid, dist=0.15)
        if lid_aside is None:
            return s.fail('unreachable')
        
        # pick_for for a lid uses the knob by default.
        held_lid, why = pick_for(r, lid, lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the Toy Block in the Box ---
    with step(r, 'put_block_in') as s:
        # Look again to update the box and block positions after removing the lid.
        sc = see(r)
        lid, box, toy_block = get_parts(sc)
        if box is None or toy_block is None:
            return s.fail('perception')
        
        # The box floor is given as 4mm thick.
        # place_in handles the carry and the descent into the container.
        block_dest = place_in(box, toy_block, floor=0.004)
        
        held_block, why = pick_for(r, toy_block, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Put the Lid back on ---
    with step(r, 'replace_lid') as s:
        # Look again to locate the lid and box.
        sc = see(r)
        lid, box, toy_block = get_parts(sc)
        if lid is None or box is None:
            return s.fail('perception')
        
        # The lid must be aligned with the box's square faces to fit the skirt.
        # The box is a 'block', so it has a .box record with .yaw.
        if box.box is None:
            return s.fail('perception')
        box_yaw = box.box.yaw
        
        # The skirt is 7mm deep. depth=0.007 allows the skirt to engage and guide the lid.
        # orient=('faces', box_yaw) ensures the square lid aligns with the square box.
        lid_dest = place_on(box, lid, depth=0.007, orient=('faces', box_yaw))
        
        held_lid, why = pick_for(r, lid, lid_dest)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_dest)
        if why:
            return s.fail(why)

    return None

