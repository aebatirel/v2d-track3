from lib5 import *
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
        # The box is at 16-20cm. Try a few distances to find a reachable spot.
        lid_aside_place = None
        for dist in [0.08, 0.10, 0.06, 0.12]:
            lid_aside_place = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.02)
            if lid_aside_place is not None:
                break
        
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
        # Look again to find the box now that the lid is removed.
        sc_box = see(r)
        
        # Box could be 'tray' or 'block'.
        box = sc_box.find('tray')
        if box is None:
            all_blocks = sc_box.all('block')
            if all_blocks:
                # Box is the largest block that isn't the toy block.
                # Sort by length descending.
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                # The toy block is the smallest, so the box is the first or second largest.
                # Ensure we don't pick the toy block as the box.
                for b in all_blocks:
                    if b.length > 0.05: # Box is ~8cm, toy block is ~2.5cm.
                        box = b
                        break
        
        # Now find the toy block again (the smallest block).
        all_blocks_now = sc_box.all('block')
        if not all_blocks_now:
            return s.fail('perception')
        all_blocks_now.sort(key=lambda b: b.length)
        block_now = all_blocks_now[0]
        
        if box is None or block_now is None:
            return s.fail('perception')
        
        # Place the block in the box.
        if box.kind == 'tray':
            # Use the helper for trays. Floor is 4mm.
            block_dest = place_in(box, block_now, floor=0.004, clear_over=0.04)
        else:
            # If it's a 'block', create a custom place at the center.
            # Use a moderate hover to ensure reachability while clearing the rim.
            block_dest = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.03, 
                clear=[(box.center, box.radius, box.top)],
                compliant=True
            )
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest, compliant=True)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        
        # Find box and lid again.
        box_final = sc_final.find('tray')
        if box_final is None:
            all_blocks_f = sc_final.all('block')
            if all_blocks_f:
                all_blocks_f.sort(key=lambda b: b.length, reverse=True)
                # Box is the largest remaining block.
                box_final = all_blocks_f[0]
        
        lid_now = sc_final.find('lid')
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # Try to align the lid with the box's faces.
        orient_goal = None
        if box_final.kind == 'block' and box_final.box:
            # Try to align to box faces.
            try:
                # This might raise ValueError if 'lid' kind doesn't support 'faces'.
                orient_goal = ('faces', box_final.box.yaw)
            except ValueError:
                orient_goal = None
        elif box_final.kind == 'tray':
            try:
                # Try to align the lid's axis with the tray's axis.
                orient_goal = ('axis', math.atan2(box_final.axis[1], box_final.axis[0]))
            except ValueError:
                orient_goal = None
        
        # Reference point is plate underside. Skirt is 7mm deep.
        # Compliant descent is critical to avoid dragging the box.
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            depth=0.007, 
            orient=orient_goal, 
            gap=0.0, 
            clear_over=0.05
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Lower the lid with compliance to let the lead-in guide it.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

