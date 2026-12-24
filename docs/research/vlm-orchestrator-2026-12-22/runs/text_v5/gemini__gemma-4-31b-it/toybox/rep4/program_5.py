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
        # The box should be underneath the lid. 
        # Based on previous tests, the box might not be listed in sc.parts when covered.
        # We identify the toy block.
        block = sc.find('block') 
        
        if lid is None:
            return s.fail('perception')
        
        # The toy block should be small (~2.5cm). If the 'block' found is large (~8cm),
        # then that 'block' is actually the box.
        toy_block = None
        box_initial = None
        
        all_blocks = sc.all('block')
        for b in all_blocks:
            if b.length < 0.05:
                toy_block = b
            else:
                box_initial = b
        
        if toy_block is None:
            # If no small block is found, theperception might have failed
            # or it's very close to the box/lid.
            return s.fail('perception')

        # If box was not seen, use the lid's center and orientation as a proxy
        # because the task says the lid starts lined up with the box.
        box_center = box_initial.center if box_initial else lid.center
        box_az = box_initial.box.yaw if box_initial else lid.box.yaw if lid.box else 0.0

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Place the lid aside. 
        lid_aside_place = place_aside(r, lid, dist=0.15)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for grasps lid by knob.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        # Look again; the box should now be visible.
        sc_box = see(r)
        
        # Find the box (the large block).
        box_now = None
        all_blocks = sc_box.all('block')
        for b in all_blocks:
            if b.length > 0.05:
                box_now = b
                break
        
        if box_now is None:
            # Fallback to initial proxy if still not seen.
            box_now = sc_box.find('block', near=box_center)
            if box_now is None:
                return s.fail('perception')
        
        # Find the toy block.
        block_now = None
        for b in all_blocks:
            if b.id != box_now.id and b.length < 0.05:
                block_now = b
                break
        
        if block_now is None:
            return s.fail('perception')
            
        # Target is the inside of the box. Floor is 4mm.
        # Reference point of block is underside.
        block_dest = place_at(box_now.center, z=0.004, hover=0.06)
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        sc_final = see(r)
        
        lid_now = sc_final.find('lid')
        if lid_now is None:
            # Try finding the lid as a block if its kind changed.
            all_blocks = sc_final.all('block')
            # The lid is ~8cm and not the box.
            for b in all_blocks:
                if b.length > 0.05 and b.id != box_initial.id if box_initial else True:
                    # Check if it's far from the box_center (since it was placed aside).
                    if np.linalg.norm(b.center - box_center) > 0.05:
                        lid_now = b
                        break
            if lid_now is None:
                return s.fail('perception')
        
        # Find box for final placement.
        box_final = None
        all_blocks = sc_final.all('block')
        for b in all_blocks:
            if b.length > 0.05 and b.id != lid_now.id:
                box_final = b
                break
        
        if box_final is None:
            return s.fail('perception')
            
        # Align the lid with the box faces.
        # box_final.box.yaw gives the side normal direction.
        lid_on_place = place_on(
            box_final, 
            lid_now, 
            orient=('faces', box_final.box.yaw), 
            gap=0.0, 
            clear_over=0.05
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to slide the skirt into the lead-in.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

