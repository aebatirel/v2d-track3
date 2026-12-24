from lib5 import *

def get_parts(sc):
    """
    Helper to identify the lid, the toy box, and the toy block from a scene.
    The box is the largest part (either a 'tray' or the largest 'block').
    The toy block is the smaller 'block'.
    """
    lid = sc.find('lid')
    tray = sc.find('tray')
    blocks = sc.all('block')
    
    box, toy_block = None, None
    if tray:
        box = tray
        # The toy block is the other block seen
        toy_block = sc.find('block')
    elif len(blocks) >= 2:
        # Sort blocks by radius/size; the box is significantly larger than the toy block
        sorted_blocks = sorted(blocks, key=lambda b: b.radius, reverse=True)
        box = sorted_blocks[0]
        toy_block = sorted_blocks[1]
    
    return lid, box, toy_block

def run(r, sk):
    """
    Task: put the toy block away in the toy box.
    1. Remove the lid by the knob and place it aside.
    2. Place the toy block inside the box.
    3. Put the lid back on, aligned with the box.
    """
    
    # --- Phase 1: Perception and Setup ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid, box, toy_block = get_parts(sc)
        if lid is None or box is None or toy_block is None:
            return s.fail('perception')

    # --- Phase 2: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        # Plan a spot for the lid away from the box and block
        lid_aside = place_aside(r, lid, dist=0.15)
        if lid_aside is None:
            return s.fail('unreachable')
        
        held_lid, why = pick_for(r, lid, lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the Toy Block in the Box ---
    with step(r, 'put_block_in') as s:
        # Look again to update object positions
        sc = see(r)
        lid, box, toy_block = get_parts(sc)
        if box is None or toy_block is None:
            return s.fail('perception')
        
        # The box floor is 4mm thick
        block_dest = place_in(box, toy_block, floor=0.004)
        
        held_block, why = pick_for(r, toy_block, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Put the Lid back on ---
    with step(r, 'replace_lid') as s:
        # Look again to update object positions
        sc = see(r)
        lid, box, toy_block = get_parts(sc)
        if lid is None or box is None:
            return s.fail('perception')
        
        # Determine the yaw of the box's faces to align the lid
        # A 'block' has a .box record with .yaw; a 'tray' has .az
        box_yaw = box.box.yaw if (box.kind == 'block' and box.box) else box.az
        
        # The lid's reference point is the plate underside. 
        # The skirt is 7mm deep, so we set depth=0.007 to ensure the skirt 
        # guides the lid into the box.
        lid_dest = place_on(box, lid, depth=0.007, orient=('faces', box_yaw))
        
        held_lid, why = pick_for(r, lid, lid_dest)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_dest)
        if why:
            return s.fail(why)

    return None

