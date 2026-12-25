from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Slide the lid open using its knob.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    """
    
    # 1. Perception: Find initial objects
    with step(r, 'initial_look') as s:
        sc = see(r)
        # The knob is a separate part sitting on the lid.
        knob = sc.find('knob')
        # The lid is the part the knob is on.
        if knob is None:
            return s.fail('perception')
        lid = knob.on
        if lid is None:
            # Fallback: find the lid by kind if 'on' is not populated
            lid = sc.find('lid')
            if lid is None:
                return s.fail('perception')
        
        # Find the box (the thing the lid is on, or the large block near the lid)
        # The lid is a plate, the box is a larger rectangular block.
        # The box might be seen as a 'block' or a 'tray'.
        box = sc.find('tray')
        if box is None:
            # Find the block that is not the pedestal (the pedestal is usually further away)
            # For now, we can identify the box by its proximity to the lid.
            box = sc.find('block', near=lid.center, within=0.15)
        
        if box is None:
            return s.fail('perception')

        # Find the pedestal
        # It is a block on the table, distinct from the box.
        pedestal = sc.find('block', exclude=[box], near=r.tcp()) # Pedestal is usually nearby
        if pedestal is None:
            # Find any block that isn't the box
            blocks = sc.all(kind='block')
            for b in blocks:
                if b != box:
                    pedestal = b
                    break
        
        if pedestal is None:
            return s.fail('perception')

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # We use the slide helper. It needs a feature from protrusions.
        # The knob is the feature we use to slide the lid.
        feats = protrusions(lid)
        if not feats:
            # If protrusions doesn't see the knob on top, 
            # it might be because it's a separate 'knob' part.
            # However, the slide API expects a Rec from protrusions.
            # In these tasks, protrusions usually catches the intended grip.
            return s.fail('perception')
        
        feat = feats[0]
        # The lid slides out. Distance is ~8cm. 0.1m ensures it hits the stop.
        res_open = slide(r, lid, feat, distance=0.1)
        if res_open is None:
            return s.fail('unreachable')
        
        # Update lid and feature references from the result of slide
        lid = res_open.part
        feat = res_open.feature

    # 3. Pick the block from the box
    with step(r, 'pick_block') as s:
        sc = see(r)
        # Now that the lid is open, the block should be visible.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Plan the placement on the pedestal.
        # place_on centers the part on the pedestal's top.
        dest = place_on(pedestal, block)
        
        # Pick the block for the destination.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        # We use the feature from the open position to slide it back.
        # Distance should be negative to close. -0.1m ensures it closes fully.
        res_close = slide(r, lid, feat, distance=-0.1)
        if res_close is None:
            return s.fail('unreachable')

    # Final verification
    with step(r, 'verify') as s:
        # Verify block is on pedestal
        check_in(r, 'block', dest)
        
    return None

