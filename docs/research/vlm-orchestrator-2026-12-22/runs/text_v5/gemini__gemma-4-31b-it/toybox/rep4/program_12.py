from lib5 import *
import numpy as np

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
        
        # The toy block is a 'block'. The box might also be a 'block'.
        blocks = sc.all('block')
        toy_block = None
        if len(blocks) == 1:
            toy_block = blocks[0]
        elif len(blocks) > 1:
            # The toy block is the smaller of the blocks.
            blocks.sort(key=lambda b: b.length)
            toy_block = blocks[0]
        
        if lid is None or toy_block is None:
            return s.fail('perception')

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Try several distances to find a reachable spot.
        # The box is at 16-20cm; we look for a spot in the 12-25cm reachable range.
        lid_aside_place = None
        for dist in [0.06, 0.08, 0.12, 0.04, 0.10]:
            # Reduced clear_r to avoid failure due to the nearby toy block.
            lid_aside_place = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.02)
            if lid_aside_place is not None:
                break
        
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for handles the knob for 'lid' kind.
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
        
        # The box could be seen as a 'tray' or a 'block'.
        box = sc_box.find('tray')
        if box is None:
            all_blocks = sc_box.all('block')
            if all_blocks:
                # The box is the larger block.
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                box = all_blocks[0]
        
        # Re-identify the toy block.
        block_now = sc_box.find('block', exclude=[box] if box else [])
        
        if box is None or block_now is None:
            return s.fail('perception')
        
        # The box floor is 4mm thick.
        if box.kind == 'tray':
            # place_in is designed for trays.
            block_dest = place_in(box, block_now, floor=0.004, clear_over=0.05)
        else:
            # If it's a 'block', place_in would crash. We use place_at at the box center.
            block_dest = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.05, 
                clear=[(box.center, box.radius, box.top)]
            )
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        # Find box and lid again.
        box_final = sc_final.find('tray')
        if box_final is None:
            all_blocks = sc_final.all('block')
            if all_blocks:
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                box_final = all_blocks[0]
        
        lid_now = sc_final.find('lid')
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # The lid is square and the task states it fits in any quarter turn.
        # Since it's 'lid' kind, it doesn't have a 'box' for ('faces', ...).
        # We use orient=None and rely on the lead-in and compliance.
        orient_goal = None
        
        # Reference point is plate underside. Skirt is 7mm deep.
        # compliant=True is essential to ensure it seats without dragging the box.
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            depth=0.007, 
            orient=orient_goal, 
            gap=0.0, 
            clear_over=0.06
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None
