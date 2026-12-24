from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Put the lid back on, aligned with the box.
    
    Constraints:
    - Do not drag the box (movement < 15mm, turn < 8deg).
    - The box is Initially covered by the lid.
    - The robot is small (SO-101), so we must avoid excessive hover heights 
      to keep poses reachable.
    """

    # --- Step 1: Initial Perception ---
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The toy block is a 'block'.
        toy_block = sc.find('block', exclude=[lid])
        
        if lid is None:
            return s.fail('perception')
        if toy_block is None:
            return s.fail('perception')

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Use a smaller distance for place_aside to ensure reachability.
        # We try 0.10m, then 0.08m if that fails.
        lid_aside_place = None
        for dist in [0.10, 0.08]:
            lid_aside_place = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.05)
            if lid_aside_place is not None:
                break
        
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for automatically handles the knob for a 'lid' kind.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        # Look again; the box is now visible.
        sc_box = see(r)
        
        # The box might be seen as a 'tray' or a 'block'. 
        # Since the toy block is also a 'block', we identify the box as the larger one.
        box = sc_box.find('tray')
        if box is None:
            all_blocks = sc_box.all('block')
            if len(all_blocks) >= 2:
                # Sort by size; the box is significantly larger than the toy cube.
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                box = all_blocks[0]
        
        # Re-find the toy block in the current scene.
        block_now = sc_box.find('block', exclude=[box] if box else [])
        
        if box is None or block_now is None:
            return s.fail('perception')
        
        # The box height is ~4-5 cm. A hover of 6-8 cm is sufficient to clear the rim
        # without exceeding the reach of the small robot arm.
        # The reference point for the block is its underside.
        block_dest = place_at(box.center, z=0.004, hover=0.07)
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        # Identify box and lid again.
        box_final = sc_final.find('tray')
        if box_final is None:
            all_blocks = sc_final.all('block')
            if len(all_blocks) >= 1:
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                box_final = all_blocks[0]
        
        lid_now = sc_final.find('lid')
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # Determine orientation goal to align the square lid with the square box.
        # We use the box's face yaw for square alignment.
        if hasattr(box_final, 'box') and box_final.box:
            orient_goal = ('faces', box_final.box.yaw)
        else:
            orient_goal = ('axis', box_final.az)
            
        # The lid's reference point is the middle of the plate's underside.
        # The skirt is 7mm deep. To place the plate on the rim, we set depth=0.007
        # so the reference point is 7mm below the target height (box rim).
        # We keep clear_over low (6-7 cm) to ensure reachability.
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            depth=0.007, 
            orient=orient_goal, 
            gap=0.0, 
            clear_over=0.07
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to allow the skirt to slide into the box opening 
        # without pushing the box.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None
