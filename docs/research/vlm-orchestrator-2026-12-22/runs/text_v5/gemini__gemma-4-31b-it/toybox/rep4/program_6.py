from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Put the lid back on, aligned with the box.
    
    Constraint: Do not drag the box.
    """
    
    # --- Step 1: Initial Perception ---
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        # At the start, the toy block is the only 'block' that should be visible
        # since the box is covered by the lid.
        toy_block = sc.find('block')
        
        if lid is None:
            return s.fail('perception')
        if toy_block is None:
            return s.fail('perception')
        
        # Store initial positions for recovery if needed
        lid_start_xy = lid.center
        toy_block_start_xy = toy_block.center

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Place the lid aside.
        lid_aside_place = place_aside(r, lid, dist=0.15)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for will grasp the lid by its knob.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        sc_box = see(r)
        
        # Identify the box and the toy block.
        # After the lid is removed, the box is visible. 
        # It might be seen as a 'block' or a 'tray' (depending on height/shape).
        all_blocks = sc_box.all('block')
        all_trays = sc_box.all('tray')
        
        # The box is large (~8cm), the toy block is small (~2.5cm).
        box_now = None
        block_now = None
        
        # Find the largest block or tray as the box.
        candidates = all_blocks + all_trays
        if not candidates:
            return s.fail('perception')
        
        # Sort by length to find the box (largest) and toy block (smallest).
        sorted_parts = sorted(candidates, key=lambda p: p.length, reverse=True)
        box_now = sorted_parts[0]
        
        # The toy block should be among the remaining blocks.
        for p in sorted_parts[1:]:
            if p.kind == 'block' and p.length < 0.05:
                block_now = p
                break
        
        if box_now is None or block_now is None:
            # Fallback: search near original toy block position
            block_now = sc_box.find('block', near=toy_block_start_xy, within=0.05)
            if block_now is None:
                return s.fail('perception')
        
        # Target: inside of the box. 
        # The box floor is 4mm thick. reference point of block is underside.
        # We use place_at with a high hover to avoid colliding with the box rim.
        block_dest = place_at(box_now.center, z=0.004, hover=0.08)
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        
        # The lid was placed aside and might now be seen as a 'tray' or 'block'.
        # The box is the largest object remaining at the box center.
        box_final = None
        all_parts = sc_final.all()
        if not all_parts:
            return s.fail('perception')
        
        # Box is the largest part near the original lid position.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        box_final = sorted_parts[0]
        
        # The lid is now a part located far from the box (at the aside position).
        lid_now = None
        for p in sorted_parts[1:]:
            dist = np.linalg.norm(p.center - box_final.center)
            if dist > 0.08:
                lid_now = p
                break
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # Align the lid with the box. 
        # Use 'axis' instead of 'faces' because the lid (tray/lid kind) doesn't have a 'box' record.
        # The box is a block, so it has box.yaw.
        if box_final.box:
            box_yaw = box_final.box.yaw
        else:
            box_yaw = box_final.az
            
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            orient=('axis', box_yaw), 
            gap=0.0, 
            clear_over=0.06
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to help the skirt slide into the lead-in of the box rim.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

