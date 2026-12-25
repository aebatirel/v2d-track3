from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Put the lid back on, aligned with the box.
    """

    # --- Step 1: Initial Perception ---
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # Identify the toy block: the smallest block on the table.
        blocks = sc.all('block')
        toy_block = None
        if blocks:
            # Sort by length ascending to find the smallest (toy block).
            blocks.sort(key=lambda b: b.length)
            toy_block = blocks[0]
        
        if lid is None or toy_block is None:
            return s.fail('perception')

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Find a reachable spot to place the lid aside.
        # We use a moderate distance to ensure it stays within VIEW.
        lid_aside_place = place_aside(r, lid, dist=0.12, scene=sc, clear_r=0.02)
        if lid_aside_place is None:
            # Try a smaller distance if 12cm is not available.
            lid_aside_place = place_aside(r, lid, dist=0.08, scene=sc, clear_r=0.02)
            if lid_aside_place is None:
                return s.fail('unreachable')
            
        # pick_for automatically uses the knob for 'lid' kind.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        sc_box = see(r)
        
        # Box could be identified as a 'tray' or a 'block'.
        box = sc_box.find('tray')
        if box is None:
            all_blocks = sc_box.all('block')
            if all_blocks:
                # The box is the largest remaining block.
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                box = all_blocks[0]
        
        # Find the toy block again.
        all_blocks_now = sc_box.all('block')
        if not all_blocks_now:
            return s.fail('perception')
        all_blocks_now.sort(key=lambda b: b.length)
        block_now = all_blocks_now[0]
        
        if box is None or block_now is None:
            return s.fail('perception')
        
        # Define placement of block in the box.
        if box.kind == 'tray':
            # Use helper for trays. We reduce clear_over slightly to help reachability.
            block_dest = place_in(box, block_now, floor=0.004, clear_over=0.015)
        else:
            # Custom place for block-kind box.
            block_dest = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.03, 
                clear=[(box.center, box.radius, box.top)]
            )
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        # compliant=True prevents the block from dragging the box during insertion.
        why = put(r, held_block, block_dest, compliant=True)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        
        # Re-find box and lid.
        box_final = sc_final.find('tray')
        if box_final is None:
            all_blocks_f = sc_final.all('block')
            if all_blocks_f:
                all_blocks_f.sort(key=lambda b: b.length, reverse=True)
                box_final = all_blocks_f[0]
        
        lid_now = sc_final.find('lid')
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # Determine alignment azimuth for the lid's skirt.
        try:
            if box_final.kind == 'block' and box_final.box:
                box_az = box_final.box.yaw
            elif box_final.kind == 'tray':
                box_az = math.atan2(box_final.axis[1], box_final.axis[0])
            else:
                box_az = 0.0
        except (AttributeError, TypeError):
            box_az = 0.0
        
        # The lid is a 'lid' kind, which does not support 'faces' orientation.
        # We try 'axis' to align the lid's sides with the box.
        try:
            lid_on_place = place_on(
                box_final, 
                lid_now, 
                depth=0.007, 
                orient=('axis', box_az), 
                gap=0.0, 
                clear_over=0.04
            )
            held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        except ValueError:
            # Fallback to no orientation if 'axis' is not supported by the lid.
            lid_on_place = place_on(
                box_final, 
                lid_now, 
                depth=0.007, 
                orient=None, 
                gap=0.0, 
                clear_over=0.04
            )
            held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        
        if held_lid_back is None:
            return s.fail(why)
            
        # compliant=True allows the skirt to slide into the opening and avoids dragging the box.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

