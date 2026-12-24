from lib5 import *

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
        # We expect a lid and a block (the toy block).
        # The box might be a 'tray' or a 'block'.
        block = sc.find('block')
        
        if lid is None or block is None:
            # Try to find the block if it's a bit hidden or seen differently
            # but based on rules, the toy block is always a 'block'.
            return s.fail('perception')
        
        # Identify the box. It's either a 'tray' or a 'block' that is not the toy block.
        box = sc.find('tray')
        if box is None:
            # If there are multiple blocks, the box is the larger one.
            all_blocks = sc.all('block')
            if len(all_blocks) > 1:
                # Sort by length descending to find the box.
                all_blocks.sort(key=lambda b: b.length, reverse=True)
                box = all_blocks[0]
            else:
                # Only one block seen, and it was the toy block. Box must be a tray.
                # But if sc.find('tray') was None, we have a problem.
                pass

        if box is None:
            return s.fail('perception')
            
        # Store identities and initial box info
        box_id = box.id
        lid_id = lid.id
        block_id = block.id
        box_start_center = box.center

    # --- Step 2: Remove the lid ---
    with step(r, 'remove_lid') as s:
        # Place the lid aside. 15cm is usually safe.
        lid_aside_place = place_aside(r, lid, dist=0.15)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for will grasp the lid by its knob by default for 'lid' kind.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # --- Step 3: Put the toy block into the box ---
    with step(r, 'put_block_in') as s:
        # Look again to see the interior of the box.
        sc_box = see(r)
        
        # Re-identify box and block.
        # The box should still be at box_start_center.
        box_now = sc_box.find('tray', near=box_start_center)
        if box_now is None:
            # Find the largest block near the original center.
            blocks_near = sc_box.all('block')
            # Filter by size: the toy block is ~2.5cm, the box is ~8cm.
            box_candidates = [b for b in blocks_near if b.length > 0.05]
            if not box_candidates:
                return s.fail('perception')
            box_now = box_candidates[0]
        
        # The toy block is the small block.
        block_now = sc_box.find('block', exclude=(box_now,))
        if block_now is None:
            # Fallback: look for the smallest block.
            all_blocks = sc_box.all('block')
            if not all_blocks:
                return s.fail('perception')
            all_blocks.sort(key=lambda b: b.length)
            block_now = all_blocks[0]
            
        # Ensure we didn't accidentally pick the lid (which might be seen as a block).
        # Toy block length is 2.2-2.7 cm. Lid is ~8 cm.
        if block_now.length > 0.05:
            return s.fail('perception') # We picked the lid or box instead of the block.

        # Target is the inside of the box. Floor is 4mm thick.
        # Reference point of the block is its underside.
        block_dest = place_at(box_now.center, z=0.004, hover=0.06)
        
        held_block, why = pick_for(r, block_now, block_dest)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # --- Step 4: Put the lid back on the box ---
    with step(r, 'replace_lid') as s:
        # Final look to find the lid and the box.
        sc_final = see(r)
        
        lid_now = sc_final.find('lid')
        if lid_now is None:
            # The lid might be seen as a block now that it's lying flat.
            # It's the largest block (excluding the box).
            blocks = sc_final.all('block')
            # Remove the box from the list.
            box_now_final = sc_final.find('tray', near=box_start_center)
            if box_now_final is None:
                # Find the largest block near start center.
                box_candidates = [b for b in blocks if b.length > 0.05 and np.linalg.norm(b.center - box_start_center) < 0.05]
                box_now_final = box_candidates[0] if box_candidates else None
            
            if box_now_final:
                others = [b for b in blocks if b.id != box_now_final.id]
                if not others: return s.fail('perception')
                others.sort(key=lambda b: b.length, reverse=True)
                lid_now = others[0]
            else:
                return s.fail('perception')
        
        # Re-verify box.
        box_now_final = sc_final.find('tray', near=box_start_center)
        if box_now_final is None:
            blocks = sc_final.all('block')
            box_candidates = [b for b in blocks if b.length > 0.05]
            if not box_candidates: return s.fail('perception')
            box_now_final = box_candidates[0]
            
        # Use place_on to set the lid's reference point (underside) on the box rim.
        # The lid is square, so we align its long axis ('axis') with the box's azimuth.
        # 'axis' works for 'lid' kind because it uses the Part.axis attribute.
        lid_on_place = place_on(
            box_now_final, 
            lid_now, 
            orient=('axis', box_now_final.az), 
            gap=0.0, 
            clear_over=0.05
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to let the lid slide into the skirt lead-in (2.5mm) 
        # without pushing the box across the table.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None

