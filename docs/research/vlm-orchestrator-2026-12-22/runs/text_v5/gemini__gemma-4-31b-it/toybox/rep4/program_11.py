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
    - Use compliant=True for the lid to ensure it slides in without moving the box.
    - Handle the SO-101's limited reach carefully.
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
        # Try different distances for place_aside to find a reachable spot.
        # The robot reach is roughly 12-25cm.
        lid_aside_place = None
        for dist in [0.07, 0.10, 0.05]:
            lid_aside_place = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.05)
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
        # Look again; the box is now visible.
        sc_box = see(r)
        
        # The box might be seen as a 'tray' or a 'block'.
        box = sc_box.find('tray')
        if box is None:
            all_blocks = sc_box.all('block')
            if len(all_blocks) >= 1:
                # The box is larger than the toy cube.
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                box = all_blocks[0]
        
        # Re-find the toy block.
        block_now = sc_box.find('block', exclude=[box] if box else [])
        
        if box is None or block_now is None:
            return s.fail('perception')
        
        # Use place_in for containers.
        # The box floor is 4mm thick.
        block_dest = place_in(box, block_now, floor=0.004, clear_over=0.05)
        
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
        
        # Determine orientation goal. 
        # 'faces' only works if the part has a 'box' record.
        # For 'lid' kind, it often does not.
        orient_goal = None
        if lid_now.box is not None:
            if hasattr(box_final, 'box') and box_final.box:
                orient_goal = ('faces', box_final.box.yaw)
            else:
                orient_goal = ('axis', box_final.az)
        elif hasattr(box_final, 'box') and box_final.box:
            # If lid has no box, the library fails on 'faces'.
            # We use orient=None as suggested by the ValueError, 
            # but we attempt axis if available.
            try:
                orient_goal = ('axis', box_final.box.yaw)
            except:
                orient_goal = None
        
        # Lid reference point is middle of plate underside.
        # Skirt is 7mm deep. depth=0.007 puts plate on rim.
        # compliant=True helps the skirt slide in without dragging the box.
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

