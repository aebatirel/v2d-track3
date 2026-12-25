from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    """

    # Phase 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # The pedestal is a block. The box might be seen as a rack or a block.
        # The lid should be a 'lid' part.
        lid = sc.find('lid')
        
        # The pedestal is the only block visible at the start (block inside is hidden).
        pedestal = sc.find('block')
        
        # If lid is not found as 'lid', try to find any other part that might be the lid
        # (since it's on top of the box and might be misclassified).
        if lid is None:
            # Try to find a part that isn't the pedestal or the box.
            # The box is likely the largest part.
            all_parts = sc.all()
            if all_parts:
                # Sort by size descending; the largest is likely the box.
                sorted_parts = sorted(all_parts, key=lambda p: p.length if p.length else 0, reverse=True)
                # The lid should be the second largest or something that has a knob.
                for p in sorted_parts:
                    if p != pedestal and p.knob is not None:
                        lid = p
                        break
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Phase 2: Slide the Lid Open
    with step(r, 'open_lid') as s:
        # Find the knob feature on the lid.
        # slide() needs a feature from protrusions(). 
        # protrusions() requires the part to have a 'box' (top face rectangle).
        # Lids are flat plates, so they should have a box.
        feats = protrusions(lid)
        if not feats:
            # If protrusions fails, we might have to use the knob record directly.
            # However, slide() expects a feature record.
            # Let's try to see if we can synthesize a feature from lid.knob.
            # But the API for slide() is strict. Let's try to find a part that has the knob.
            return s.fail('perception')
        
        # The knob is the round protrusion.
        knob = feats[0]
        
        # Slide the lid open.
        # distance: The lid slides out 7.8-8.6 cm. We slide 10cm to hit the stop.
        # The direction is determined by the feature's normal.
        # We need to ensure we pull the lid OUT.
        # The knob is on the end that slides out.
        # slide() returns the result of the motion.
        res = slide(r, lid, knob, distance=0.10)
        if res is None:
            return s.fail('grasp_miss')
        
        # Update lid to the new look provided by slide
        lid = res.part if res.part else lid
        s.note(lid_opened=True)

    # Phase 3: Extract Block and Place on Pedestal
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block inside is now visible.
        all_blocks = sc.all('block')
        
        # Identify the target block (not the pedestal).
        candidates = [b for b in all_blocks if b.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        
        # Target block is the smaller one.
        target_block = min(candidates, key=lambda b: b.length if b.length else 1.0)
        
        # Plan destination on top of the pedestal.
        # We want the block standing upright.
        dest_ped = place_on(pedestal, target_block)
        
        # Pick the block.
        held_block, why = pick_for(r, target_block, dest_ped)
        if held_block is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why = put(r, held_block, dest_ped)
        if why:
            return s.fail(why)
        
        s.note(block_placed=True)

    # Phase 4: Slide the Lid Closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid again in its open position.
        lid = sc.find('lid')
        if lid is None:
            # Fallback to finding it by ID
            lid = sc.get(lid) if lid else None
            if lid is None:
                # Try searching all parts for a knob
                for p in sc.all():
                    if p.knob is not None:
                        lid = p
                        break
        
        if lid is None:
            return s.fail('perception')
            
        feats = protrusions(lid)
        if not feats:
            return s.fail('perception')
        
        knob = feats[0]
        
        # Slide back to close. Distance is negative to push it in.
        # 12cm should be enough to hit the closed stop.
        res = slide(r, lid, knob, distance=-0.12)
        if res is None:
            return s.fail('grasp_miss')
        
        s.note(lid_closed=True)

    return None

