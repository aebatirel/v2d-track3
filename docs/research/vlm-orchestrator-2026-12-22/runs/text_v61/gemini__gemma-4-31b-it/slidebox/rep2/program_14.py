from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    
    Strategy:
    1. Initial perception: Find the knob, the lid it sits on, and the pedestal.
    2. Open the lid: Use the 'slide' primitive. We identify the lid's knob as the sliding feature.
    3. Target identification: Find the small block revealed inside the box.
    4. Move block: Pick the target block and place it on the pedestal.
    5. Close the lid: Use 'slide' to return the lid to its original position.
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
            # Backup: look for a block near the knob
            lid = sc.find('block', near=knob)
            if lid is None:
                return s.fail('perception')
            
        # Identify the pedestal. It is a block on the table.
        # At the start, only the pedestal and possibly the box are seen as blocks.
        # The pedestal is always the smallest block.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        pedestal = sorted(all_blocks, key=lambda p: p.length)[0]

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        # 'slide' requires a feature Rec. We first try protrusions().
        # If the knob is considered a top-feature, protrusions() might not find it.
        # However, 'slide' is the intended tool. We try the most likely feature.
        try:
            feats = protrusions(lid)
            if feats:
                knob_feat = feats[0]
            else:
                # If protrusions fails, we attempt to use the knob Part as the feature.
                # The library may accept the Part if it matches the required interface.
                knob_feat = knob
            
            # Slide the lid out. Distance 0.09m covers the max slide range (~0.086m).
            res_open = slide(r, lid, knob_feat, distance=0.09)
            if res_open is None:
                return s.fail('unreachable')
            
            # Update current scene from the slide result.
            sc = res_open.scene
            # Store the feature for closing the lid later.
            last_feat = res_open.feature
        except Exception as e:
            r.log(f'slide_open_exception: {str(e)}')
            return s.fail('perception')

    # 3. Pick the block and place on pedestal
    with step(r, 'pick_block') as s:
        # The target block is now visible.
        # It is a block that is not the pedestal and not the box.
        all_blocks_now = sc.all('block')
        # Target is one of the blocks. It's the one that isn't the pedestal 
        # and isn't the largest (which would be the box).
        # Sort by length: [TargetBlock (~2cm), Pedestal (~3.5cm), Box (~11cm)]
        # But Target and Pedestal are similar. Let's use the known pedestal identity.
        others = [p for p in all_blocks_now if p.id != pedestal.id]
        if not others:
            # Try one more look if the block wasn't immediately seen.
            sc = see(r)
            all_blocks_now = sc.all('block')
            others = [p for p in all_blocks_now if p.id != pedestal.id]
            if not others:
                return s.fail('perception')
        
        # The target block is the smallest among the 'others' (the box is the largest).
        target_block = sorted(others, key=lambda p: p.length)[0]
        
        # Get fresh reference for pedestal from current scene.
        ped_now = sc.get(pedestal)
        if ped_now is None:
            ped_now = sc.find('block', near=pedestal.center)
            if ped_now is None:
                return s.fail('perception')

        # Plan placing the block on the pedestal.
        # place_on handles the centering and height.
        dest_ped = place_on(ped_now, target_block)
        
        held_b, why = pick_for(r, target_block, dest_ped, at='mid', retries=2)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        # Refresh perception for the final slide.
        sc_final = see(r)
        lid_final = sc.get(lid)
        if lid_final is None:
            # Search for the lid again via the knob.
            knob_final = sc_final.find('knob')
            if knob_final is None:
                return s.fail('perception')
            lid_final = knob_final.on or sc_final.find('block', near=knob_final)
        
        if lid_final is None:
            return s.fail('perception')
            
        try:
            # Use the feature recovered from the previous slide if possible.
            # Otherwise, try protrusions again.
            feats_final = protrusions(lid_final)
            knob_feat_final = feats_final[0] if feats_final else last_feat
            
            # Slide the lid back. -0.1m ensures it hits the stop.
            res_close = slide(r, lid_final, knob_feat_final, distance=-0.1)
            if res_close is None:
                return s.fail('unreachable')
        except Exception as e:
            r.log(f'slide_close_exception: {str(e)}')
            return s.fail('perception')

    return None
