from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid and the pedestal.
    2. Slide the lid open using the knob.
    3. Identify the hidden block now that the lid is open.
    4. Move the block from the box to the pedestal.
    5. Slide the lid closed again.
    """

    # 1. Initial Look: Find lid and pedestal
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The pedestal is a block standing on the table.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')

    # 2. Open the lid
    # The 'slide' primitive is specifically designed for this: it finds a feature (knob),
    # grasps it, and moves it along its normal until it reaches the target distance 
    # or hits a physical stop (resistance).
    with step(r, 'open_lid') as s:
        # Find the knob protrusion on the lid.
        # Note: protrusions() requires the part to have a 'box' record.
        try:
            prots = protrusions(lid)
        except Exception:
            return s.fail('perception')
            
        if not prots:
            return s.fail('perception')
        
        knob = prots[0]
        # Pull the lid open. A distance of 0.1m (10cm) is more than the maximum 
        # slide (8.6cm), ensuring it hits the end stop.
        res_open = slide(r, lid, knob, 0.1)
        if res_open is None:
            return s.fail('unreachable')
        
        # Store the updated knob position for closing later.
        last_knob = res_open.feature

    # 3. Identify and pick the target block
    with step(r, 'get_block') as s:
        sc = see(r)
        # Now that the lid is open, we should see two blocks: the pedestal and the target.
        # Find the one that is not the pedestal.
        target_block = sc.find('block', exclude=[pedestal])
        
        if target_block is None:
            return s.fail('perception')
            
        # Define destination: on top of the pedestal.
        dest_block = place_on(pedestal, target_block)
        
        # Pick the block for the destination.
        held_block, why = pick_for(r, target_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        # Place the block on the pedestal.
        why_put = put(r, held_block, dest_block)
        if why_put:
            return s.fail(why_put)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid again to get its current identity/pose.
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')

        # Push the lid closed. A distance of -0.1m ensures it hits the back stop.
        res_close = slide(r, lid_now, last_knob, -0.1)
        if res_close is None:
            return s.fail('unreachable')

    return None
