from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Put the lid back on, aligned with the box.
    """
    
    # Step 1: Initial Perception
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        block = sc.find('block')
        
        if lid is None or block is None:
            return s.fail('perception')
        
        # Save the lid's initial position to help find the box later
        lid_start_center = lid.center

    # Step 2: Remove the lid
    with step(r, 'remove_lid') as s:
        # Place the lid aside. dist=0.15m should be enough to clear the area.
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
            
    # Step 3: Put the toy block into the box
    with step(r, 'put_block_in') as s:
        # Now that the lid is removed, look for the box.
        sc_box = see(r)
        # The box might be seen as a 'tray' (if < 4.5cm) or a 'block' (if >= 4.5cm).
        box = sc_box.find('tray')
        if box is None:
            box = sc_box.find('block', near=lid_start_center)
        
        if box is None:
            return s.fail('perception')
        
        # Target is the inside of the box. Floor is 4mm thick.
        # Use place_at as it works regardless of whether 'box' is a tray or a block.
        block_dest = place_at(box.center, z=0.004, hover=0.06)
        
        # Re-find the block in the new scene.
        block_now = sc_box.get(block)
        if block_now is None:
            # Fallback search if block moved or identity shifted.
            block_now = sc_box.find('block', exclude=(box,))
            if block_now is None:
                return s.fail('perception')

        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # Step 4: Put the lid back on the box
    with step(r, 'replace_lid') as s:
        # Look again to find the lid and the box.
        sc_final = see(r)
        lid_now = sc_final.find('lid')
        box_now = sc_final.find('tray')
        if box_now is None:
            box_now = sc_final.find('block', near=lid_start_center)
            
        if lid_now is None or box_now is None:
            return s.fail('perception')
            
        # Use place_on to set the lid's reference point (underside) on the box rim.
        # orient=('faces', box_now.az) aligns the square lid with the square box.
        # The lid's az is used by 'faces' on a block to align its sides.
        lid_on_place = place_on(
            box_now, 
            lid_now, 
            orient=('faces', box_now.az), 
            gap=0.0, 
            clear_over=0.05
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to let the lid slide into the skirt lead-in without
        # dragging the box across the table.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

