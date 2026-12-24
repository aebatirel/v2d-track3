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
        toy_block = sc.find('block')
        
        if lid is None:
            return s.fail('perception')
        if toy_block is None:
            return s.fail('perception')
        
        lid_start_xy = lid.center
        toy_block_start_xy = toy_block.center

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # To prevent the lid from covering the toy block, we use the current scene 
        # and a clearance radius in place_aside.
        lid_aside_place = place_aside(r, lid, dist=0.15, scene=sc, clear_r=0.05)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for handles picking the lid by its knob.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        sc_box = see(r)
        
        # The box is the largest object (tray or block).
        # The toy block is the small block.
        candidates = sc_box.all('tray') + sc_box.all('block')
        if not candidates:
            return s.fail('perception')
        
        # Sort by length to distinguish box from block.
        sorted_parts = sorted(candidates, key=lambda p: p.length, reverse=True)
        box_now = sorted_parts[0]
        
        # Find the toy block among the remaining parts.
        block_now = None
        for p in sorted_parts[1:]:
            if p.kind == 'block' and p.length < 0.05:
                block_now = p
                break
        
        # If not found by size, find the block nearest to the initial position.
        if block_now is None:
            block_now = sc_box.find('block', near=toy_block_start_xy, within=0.06)
            
        if box_now is None or block_now is None:
            return s.fail('perception')
        
        # Place the block inside the box.
        # Box floor is ~4mm. Reference point of block is underside.
        # Using a high hover to ensure it doesn't hit the box rim.
        block_dest = place_at(box_now.center, z=0.004, hover=0.10)
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        
        # Box is the largest part near the original box center.
        all_parts = sc_final.all()
        if not all_parts:
            return s.fail('perception')
            
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        box_final = sorted_parts[0]
        
        # Lid is the part far from the box.
        lid_now = None
        for p in sorted_parts[1:]:
            dist = np.linalg.norm(p.center - box_final.center)
            if dist > 0.08:
                lid_now = p
                break
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # Alignment: The lid must be aligned with the box.
        # Both are square. Aligning their long axes (which are the sides) aligns them.
        # We use box_final.axis for the orientation goal.
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            orient=('axis', box_final.axis), 
            gap=0.0, 
            clear_over=0.06
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to let the skirt slide into the lead-in of the box rim.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

