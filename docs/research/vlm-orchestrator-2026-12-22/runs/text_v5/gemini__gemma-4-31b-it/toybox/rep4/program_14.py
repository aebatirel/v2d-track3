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
        # Try to find a reachable spot to place the lid aside.
        lid_aside_place = None
        for dist in [0.10, 0.08, 0.12, 0.06]:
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
        
        # Box could be identified as a 'tray' or a 'block'.
        box = sc_box.find('tray')
        if box is None:
            all_blocks = sc_box.all('block')
            if all_blocks:
                # Sort by size descending to find the box.
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                # Box is roughly 8cm, toy block is roughly 2.5cm.
                for b in all_blocks:
                    if b.length > 0.05: 
                        box = b
                        break
        
        # Find the toy block again in the new look.
        all_blocks_now = sc_box.all('block')
        if not all_blocks_now:
            return s.fail('perception')
        all_blocks_now.sort(key=lambda b: b.length)
        block_now = all_blocks_now[0]
        
        if box is None or block_now is None:
            return s.fail('perception')
        
        # Define placement of block in the box.
        if box.kind == 'tray':
            # Use the helper for trays. Floor is 4mm.
            block_dest = place_in(box, block_now, floor=0.004, clear_over=0.04)
        else:
            # If it's a 'block', create a custom place at the center.
            block_dest = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.04, 
                clear=[(box.center, box.radius, box.top)]
            )
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True to prevent dragging the box during insertion.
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
                box_final = all_blocks_f[0]
        
        lid_now = sc_final.find('lid')
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # Align the lid with the box. 
        # Lids are square plates; 'faces' is used for block sides.
        # Try to determine the correct orientation azimuth.
        orient_goal = None
        try:
            if box_final.kind == 'block' and box_final.box:
                # Use the box's yaw to align the lid's sides.
                orient_goal = ('faces', box_final.box.yaw)
            elif box_final.kind == 'tray':
                # Use tray axis.
                az = math.atan2(box_final.axis[1], box_final.axis[0])
                orient_goal = ('axis', az)
        except (ValueError, TypeError):
            orient_goal = None
        
        # Reference point is plate underside. Skirt is 7mm deep.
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
            
        # Use compliant=True to allow the lead-in to guide the lid and avoid moving the box.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None
