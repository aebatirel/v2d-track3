from lib5 import *

def get_toy_block(sc):
    """
    Finds the toy block in the scene.
    The toy block is a small cube (around 2.2-2.7 cm).
    """
    blocks = sc.all('block')
    # The toy block is the smallest block in the scene (usually the only one
    # if the box is not seen, or the smaller of two if the box is seen).
    if not blocks:
        return None
    return sorted(blocks, key=lambda b: b.radius)[0]

def run(r, sk):
    """
    Task: put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Place the toy block into the box.
    3. Put the lid back on, aligned with the box's faces.
    """
    
    # --- Phase 1: Initial Look and Remove Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Plan a spot for the lid far enough from the box and block.
        # The box is likely under the lid, so we move the lid away from its current center.
        lid_aside = place_aside(r, lid, dist=0.15)
        if lid_aside is None:
            return s.fail('unreachable')
        
        # pick_for for a lid handles the knob by default.
        held_lid, why = pick_for(r, lid, lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Perception and Put Block in Box ---
    with step(r, 'put_block_in') as s:
        # Now that the lid is gone, the box should be visible as a block.
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 2:
            # We need at least the box and the toy block.
            return s.fail('perception')
        
        # The box is the larger block, the toy block is the smaller one.
        sorted_blocks = sorted(blocks, key=lambda b: b.radius, reverse=True)
        box = sorted_blocks[0]
        toy_block = sorted_blocks[-1]
        
        # The box is likely not a 'tray' (not > 9cm long) or 'cup', 
        # so place_in(box, ...) might raise ValueError.
        # We use place_at with a hover height above the box's rim.
        # The box's floor is 4mm thick.
        floor_z = 0.004
        # Hover height: Box top is around 0.04-0.048m. We go 2cm above that.
        hover_z = box.top + 0.02
        
        # We want the block placed at the center of the box.
        # To avoid dragging the box, we use a high hover and a slow descent.
        block_dest = place_at(box.center, z=floor_z, hover=hover_z, descent_speed=0.02)
        
        held_block, why = pick_for(r, toy_block, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the Lid back on ---
    with step(r, 'replace_lid') as s:
        # Final look to find the lid (moved aside) and the box (to align).
        sc = see(r)
        lid = sc.find('lid')
        # The box is the largest block again.
        blocks = sc.all('block')
        if not blocks or lid is None:
            return s.fail('perception')
        box = sorted(blocks, key=lambda b: b.radius, reverse=True)[0]
        
        if box.box is None:
            return s.fail('perception')
            
        # The lid must be aligned with the box's square faces for the skirt to fit.
        box_yaw = box.box.yaw
        
        # The skirt is 7mm deep. We use depth=0.007 for a guided descent.
        # orient=('faces', box_yaw) aligns the square lid with the box.
        lid_dest = place_on(box, lid, depth=0.007, orient=('faces', box_yaw), descent_speed=0.02)
        
        held_lid, why = pick_for(r, lid, lid_dest)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_dest)
        if why:
            return s.fail(why)

    return None

