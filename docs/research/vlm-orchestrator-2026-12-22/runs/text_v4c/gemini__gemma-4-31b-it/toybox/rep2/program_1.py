from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    The box must not be dragged and the lid must be aligned to fit the skirt.
    """

    # 1. Remove the lid
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The box is likely a 'tray' because it's a square box open at the top.
        box = sc.find('tray')
        if box is None:
            # If it's slightly too tall for 'tray', it might be a 'block'.
            # The box is the largest non-lid, non-block object (roughly 8cm vs block's 2.5cm).
            blocks = sc.all('block')
            if blocks:
                # Sort by radius (largest first) to identify the box.
                box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # Place the lid aside to clear the box.
        dest_lid_aside = place_aside(r, lid, dist=0.15)
        if dest_lid_aside is None:
            return s.fail('perception')
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid down.
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 2. Put the block in the box
    with step(r, 'put_block') as s:
        sc = see(r)
        # Find the block, excluding the box if it was identified as a 'block'.
        block = sc.find('block', exclude=[box] if box else [])
        if block is None:
            return s.fail('perception')
        
        # The box is a tray; place the block on its floor.
        if box.kind == 'tray':
            dest_block = place_in(box, block, floor=0.004)
        else:
            # Fallback if box is a block: put it at the center at floor height.
            dest_block = place_at(box.center, z=0.004, hover=box.top + 0.02)
            
        held_block, why = pick_for(r, block, dest_block)
        if held_block is None:
            return s.fail(why)
        
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # 3. Replace the lid
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # To align the lid's skirt with the square box, we align the lid's axis
        # with the box's azimuth.
        az = box.az if box.az is not None else (math.atan2(box.axis[1], box.axis[0]) if box.axis else 0.0)
        
        # place_on puts the reference point (underside of lid plate) on box.top.
        # depth=0.007 accounts for the 7mm skirt hanging inside.
        dest_lid_back = place_on(box, lid, depth=0.007, orient=('axis', az))
        
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Lower carefully to fit the skirt.
        why = put(r, held_lid, dest_lid_back)
        if why:
            return s.fail(why)

    return None

