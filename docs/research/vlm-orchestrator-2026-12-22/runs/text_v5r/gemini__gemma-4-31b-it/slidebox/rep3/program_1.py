from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Fetch the block from the sliding-lid box.
    1. Open the sliding lid by its knob.
    2. Take the block from inside the box.
    3. Place the block on the pedestal.
    4. Close the sliding lid.
    """
    
    with step(r, 'initial_look') as s:
        sc = see(r)
        # Identify the box, lid, and pedestal
        # The box is the largest block, the pedestal is medium, 
        # the lid should be identified as 'lid' if it fits the description.
        lid = sc.find('lid')
        box = None
        pedestal = None
        
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
            
        # Sort blocks by size to differentiate box and pedestal
        sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
        
        # The largest is likely the box
        box = sorted_blocks[0]
        # The second largest/medium one is likely the pedestal
        if len(sorted_blocks) > 1:
            pedestal = sorted_blocks[1]
        
        # If the lid wasn't found as 'lid', it might be a 'block'
        # But based on API, a plate with a knob is a 'lid'
        if lid is None:
            # Search for a block that isn't the box or pedestal and looks like a lid
            for b in blocks:
                if b.id != box.id and (pedestal is None or b.id != pedestal.id):
                    # A lid is flat and has a knob (protrusion)
                    if b.width < 0.05: # Lid is thin
                        lid = b
                        break
        
        if lid is None or box is None or pedestal is None:
            return s.fail('perception')

    # Determine the knob position and slide direction
    # If it's a 'lid' kind, use lid.knob. If it's a 'block', look for protrusions.
    if lid.kind == 'lid':
        knob_center = lid.knob['center']
        knob_top = lid.knob['top']
    else:
        prots = protrusions(lid)
        if not prots:
            return s.fail('perception')
        knob_center = prots[0].center
        knob_top = prots[0].top

    # The lid slides out over the end the knob is near.
    # The direction is from the center of the lid towards the knob.
    slide_dir = knob_center - lid.center
    slide_dir /= np.linalg.norm(slide_dir)

    with step(r, 'open_lid') as s:
        # Grasp the knob
        # Use a dummy place at the knob center to force pick_for to grasp the knob
        # 'at=top' for lids/knobs ensures we grab the top part
        target_grasp_place = place_at(knob_center, z=knob_top)
        held_lid, why = pick_for(r, lid, target_grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
            
        # Move the lid open (approx 9 cm)
        current_ref = held_lid.where(r)
        target_ref = current_ref + slide_dir * 0.09
        # Move horizontally to avoid dragging the box
        # move_object moves the held part's reference point to the target Place
        move_object(r, held_lid, place_at(target_ref, z=current_ref[2]), T=2.0)
        
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        sc = see(r)
        # The target block is now visible inside the box
        # It is a small block (approx 2cm square)
        target_block = None
        for b in sc.all('block'):
            # It's not the box, and not the pedestal
            if b.id != box.id and (pedestal is None or b.id != pedestal.id):
                target_block = b
                break
        
        if target_block is None:
            return s.fail('perception')
            
        # Place the block on the pedestal
        dest = place_on(pedestal, target_block)
        held_block, why = pick_for(r, target_block, dest)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Find the lid again (it's now open)
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            # Fallback to block search
            for b in sc.all('block'):
                if b.id != box.id and (pedestal is None or b.id != pedestal.id):
                    lid_open = b
                    break
        
        if lid_open is None:
            return s.fail('perception')

        # Re-calculate knob position and grasp
        if lid_open.kind == 'lid':
            knob_center_open = lid_open.knob['center']
            knob_top_open = lid_open.knob['top']
        else:
            prots = protrusions(lid_open)
            if not prots:
                return s.fail('perception')
            knob_center_open = prots[0].center
            knob_top_open = prots[0].top

        target_grasp_place_close = place_at(knob_center_open, z=knob_top_open)
        held_lid_close, why = pick_for(r, lid_open, target_grasp_place_close, at='top')
        if held_lid_close is None:
            return s.fail(why)
            
        # Move the lid back (opposite direction of slide_dir)
        current_ref_close = held_lid_close.where(r)
        target_ref_close = current_ref_close - slide_dir * 0.09
        move_object(r, held_lid_close, place_at(target_ref_close, z=current_ref_close[2]), T=2.0)
        
        let_go(r, held_lid_close)

    return None

