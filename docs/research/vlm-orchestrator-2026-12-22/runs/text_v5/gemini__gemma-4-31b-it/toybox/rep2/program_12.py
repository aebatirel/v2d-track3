from lib5 import *
import numpy as np

def find_task_parts(sc):
    """
    Robustly identify the lid, box, and toy block.
    Lid: ~8.6cm, Box: ~8cm, Toy: ~2.5cm.
    Lid usually seen as 'lid', box as 'tray' or 'block'.
    """
    lid = sc.find('lid')
    box = sc.find('tray')
    
    # Get all blocks to resolve ambiguities
    blocks = sc.all('block')
    
    # If lid not found by kind, look for the largest block (since lid is slightly larger than box)
    if lid is None:
        sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
        if sorted_blocks:
            lid = sorted_blocks[0]
            blocks = sorted_blocks[1:]
        else:
            blocks = []
    else:
        blocks = [b for b in blocks if b != lid]
    
    # If box not found by kind, look for the next largest block
    if box is None:
        sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
        if sorted_blocks:
            box = sorted_blocks[0]
            blocks = sorted_blocks[1:]
        else:
            blocks = []
    else:
        blocks = [b for b in blocks if b != box]
        
    # The toy block is the smallest remaining block
    toy = None
    if blocks:
        toy = min(blocks, key=lambda b: b.length)
        
    return lid, box, toy

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Replace the lid, ensuring it's aligned and the box doesn't move.
    """

    # --- Phase 1: Remove Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid, box, toy = find_task_parts(sc)
        if lid is None:
            return s.fail('perception')

        # Try a few distances for placing the lid aside
        place_lid_aside = None
        for d in [0.12, 0.10, 0.08]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.02)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        # Look again after removing lid
        sc = see(r)
        lid, box, toy = find_task_parts(sc)
        
        if box is None or toy is None:
            # Try one more look in case the toy was obscured
            sc = see(r)
            lid, box, toy = find_task_parts(sc)
            if box is None or toy is None:
                return s.fail('perception')

        # To avoid 'unreachable' failures at the carry height,
        # we use a low-profile placing goal if the box is near reach limits.
        if box.kind == 'tray':
            dest_block = place_in(box, toy, floor=0.004, clear_over=0.01)
        else:
            # If box seen as a block, the top is box.top.
            # We use a tighter hover to ensure reachability.
            dest_block = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.02,
                clear=[(box.center, box.radius, box.top)]
            )
        
        held_block, why = pick_for(r, toy, dest_block)
        if held_block is None:
            # If unreachable, try a different hover height
            dest_block.hover = box.top + 0.01 if hasattr(box, 'top') else 0.05
            held_block, why = pick_for(r, toy, dest_block)
            if held_block is None:
                return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid, box, toy = find_task_parts(sc)
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # Orientation: The lid must align with the box's sides.
        orient_goal = None
        if box.kind == 'block' and box.box is not None:
            yaw = box.box.yaw
            if lid.box is not None:
                orient_goal = ('faces', yaw)
        elif box.kind == 'tray':
            # Tray has an axis; compute yaw from it.
            yaw = np.arctan2(box.axis[1], box.axis[0])
            if lid.box is not None:
                orient_goal = ('faces', yaw)
        
        # Use depth=0.007 for the lid's skirt.
        # compliant=True in put() prevents pushing the box.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=orient_goal,
            clear_over=0.02
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Execute replacement with compliance to ensure it seats without sliding the box.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
