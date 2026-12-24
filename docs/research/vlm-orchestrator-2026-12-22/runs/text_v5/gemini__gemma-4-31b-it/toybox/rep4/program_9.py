from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Put the lid back on, aligned with the box.
    
    Constraint: Do not drag the box over the table.
    
    Key Insight: The box is initially hidden under the lid because the lid overhangs 
    the box walls. We must use the lid's position and orientation as a proxy for 
    the box until the lid is removed.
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
        
        # The box is entirely hidden under the lid. 
        # We use the lid's center and azimuth as the box's initial coordinates.
        box_center_proxy = lid.center
        box_az_proxy = lid.az

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Place lid aside to reveal the box.
        lid_aside_place = place_aside(r, lid, dist=0.12, scene=sc, clear_r=0.05)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for automatically grasps the lid by its knob.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        # Look again; the box should now be visible as a 'tray' or 'block'.
        sc_box = see(r)
        # The box is likely the largest 'tray' or the 'block' that isn't the toy block.
        box = sc_box.find('tray') or sc_box.find('block', exclude=[toy_block])
        block_now = sc_box.get(toy_block) or sc_box.find('block', exclude=[box])
        
        if box is None or block_now is None:
            return s.fail('perception')
        
        # The box is ~4-5 cm tall. We use place_at with a high hover 
        # to descend vertically into the box without hitting the rim.
        # Reference point for block is the underside. Floor is ~4mm.
        block_dest = place_at(box.center, z=0.004, hover=0.12)
        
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
        
        # Determine orientation goal for the square lid to align with the square box.
        if hasattr(box_final, 'box') and box_final.box:
            orient_goal = ('faces', box_final.box.yaw)
        else:
            orient_goal = ('axis', box_final.az)
            
        # The lid's reference point is the middle of its underside (bottom of the skirt).
        # The skirt is 7mm deep. To have the plate sit on the rim, 
        # we set depth=0.007 so the reference point is 7mm below the rim.
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            depth=0.007, 
            orient=orient_goal, 
            gap=0.0, 
            clear_over=0.12
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to allow the lid's skirt to slide into the box's lead-in.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

