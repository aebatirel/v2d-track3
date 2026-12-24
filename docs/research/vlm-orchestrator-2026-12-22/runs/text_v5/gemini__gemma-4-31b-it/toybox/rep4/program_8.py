from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Put the lid back on, aligned with the box.
    
    Constraint: Do not drag the box over the table.
    """

    # --- Step 1: Initial Perception ---
    with step(r, 'perception_initial') as s:
        sc = see(r)
        # The lid is specifically typed as 'lid'.
        lid = sc.find('lid')
        # The toy block is a 'block'. We exclude the lid if it's misclassified.
        toy_block = sc.find('block', exclude=[lid])
        
        if lid is None:
            return s.fail('perception')
        if toy_block is None:
            return s.fail('perception')
        
        # The box is likely the part the lid is standing on.
        box = lid.on
        if box is None:
            # Fallback: look for a tray or another block.
            box = sc.find('tray') or sc.find('block', exclude=[toy_block])
        
        if box is None:
            return s.fail('perception')

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Reduced distance to ensure the placement is reachable.
        # In previous attempts, 0.15m was too far (outside workspace).
        lid_aside_place = place_aside(r, lid, dist=0.10, scene=sc, clear_r=0.05)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for plans a grasp by the knob for a 'lid' part.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        # Look again to update positions after moving the lid.
        sc_box = see(r)
        box_now = sc_box.get(box) or sc_box.find('tray') or sc_box.find('block', exclude=[toy_block])
        block_now = sc_box.get(toy_block) or sc_box.find('block', exclude=[box_now])
        
        if box_now is None or block_now is None:
            return s.fail('perception')
        
        # The box is 4.0-4.8 cm tall. If it's seen as a 'block' (not 'tray'), 
        # place_in will fail. We use place_at with a high hover to safely clear the rim.
        # Floor is ~4mm.
        block_dest = place_at(box_now.center, z=0.004, hover=0.15)
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        box_final = sc_final.get(box) or sc_final.find('tray') or sc_final.find('block', exclude=[toy_block])
        lid_now = sc_final.find('lid')
        
        if lid_now is None or box_final is None:
            return s.fail('perception')
        
        # The lid must be aligned with the box's square faces.
        # Use 'faces' orientation if it's a block with a box record, else use the axis.
        if box_final.kind == 'block' and box_final.box:
            orient_goal = ('faces', box_final.box.yaw)
        else:
            orient_goal = ('axis', box_final.axis)
            
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            orient=orient_goal, 
            gap=0.0, 
            clear_over=0.10
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to allow the skirt to slide into the lead-in of the box rim.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

