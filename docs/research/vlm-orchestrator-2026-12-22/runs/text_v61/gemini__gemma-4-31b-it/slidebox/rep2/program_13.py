from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    
    Strategy:
    1. Use 'slide' to open the lid by its knob.
    2. Identify the block inside the box and the pedestal.
    3. Pick the block and place it on the pedestal using 'place_on'.
    4. Use 'slide' to close the lid.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob sits on.
        lid = knob.on
        if lid is None:
            return s.fail('perception')
            
        # Identify the box and pedestal from remaining blocks.
        # The box is the large rectangular container; the pedestal is the small square block.
        all_blocks = sc.all('block', exclude=(lid,))
        if len(all_blocks) < 2:
            return s.fail('perception')
        
        # Box is the largest, Pedestal is the smallest.
        sorted_blocks = sorted(all_blocks, key=lambda p: p.length, reverse=True)
        box = sorted_blocks[0]
        pedestal = sorted_blocks[-1]

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        try:
            # Find the knob feature on the lid for sliding.
            features = protrusions(lid)
            if not features:
                return s.fail('perception')
            knob_feat = features[0]
            
            # Slide the lid out. distance=0.09m ensures it opens fully (max is ~0.086m)
            # as 'slide' stops at resistance.
            res_open = slide(r, lid, knob_feat, distance=0.09)
            if res_open is None:
                return s.fail('unreachable')
            
            # Use the updated scene from the slide result.
            sc = res_open.scene
        except Exception as e:
            return s.fail(f'slide_error: {str(e)}')

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        # The block is now visible inside the box.
        # It is the block that is not the box, pedestal, or lid.
        target_block = sc.find('block', exclude=(box, pedestal, lid))
        if target_block is None:
            # Try one more look to be sure.
            sc = see(r)
            target_block = sc.find('block', exclude=(box, pedestal, lid))
            if target_block is None:
                return s.fail('perception')
        
        # Use the most recent reference for the pedestal to avoid coordinate drift.
        ped_now = sc.get(pedestal)
        if ped_now is None:
            ped_now = sc.find('block', exclude=(box, target_block, lid))
            if ped_now is None:
                return s.fail('perception')

        # Plan placing the block on the pedestal.
        dest_ped = place_on(ped_now, target_block)
        
        held_b, why = pick_for(r, target_block, dest_ped, at='mid', retries=2)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        # Refresh perception to find the knob and lid in their current positions.
        sc_final = see(r)
        knob_final = sc_final.find('knob')
        if knob_final is None:
            return s.fail('perception')
        
        lid_final = knob_final.on
        if lid_final is None:
            return s.fail('perception')
            
        try:
            features_final = protrusions(lid_final)
            if not features_final:
                return s.fail('perception')
            knob_feat_final = features_final[0]
            
            # Slide the lid back. -0.1m ensures it closes fully against the stop.
            res_close = slide(r, lid_final, knob_feat_final, distance=-0.1)
            if res_close is None:
                return s.fail('unreachable')
        except Exception as e:
            return s.fail(f'close_error: {str(e)}')

    return None
