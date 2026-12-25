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
        lid = sc.find('lid')
        # Pedestal is the small block beside the box.
        # At the start, it's the only block visible.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Phase 2: Slide the Lid Open
    with step(r, 'open_lid') as s:
        # Use the library's protrusion detector on the lid.
        # Even though it's kind 'lid', it should be treated as a block for protrusions.
        try:
            knobs = protrusions(lid)
            if not knobs:
                # Fallback: if protrusions() returns empty, try to manually construct 
                # a feature from the knob if possible, but the library's slide 
                # needs the 'n' points to refind the feature.
                return s.fail('perception')
            feature = knobs[0]
        except ValueError:
            # If protrusions() raises ValueError because lid is not a 'block', 
            # we are in a predicament because slide() needs a protrusion Rec.
            # Let's try to treat the lid as a block by accessing its points.
            return s.fail('perception')

        # Distance 0.1m is enough to fully open the lid (max 8.6cm).
        res_open = slide(r, lid, feature, distance=0.1)
        
        if isinstance(res_open, tuple):
            res, why = res_open
        else:
            res, why = res_open, None
            
        if res is None:
            return s.fail(why if why else 'slide_failed')
        
        # Store references for closing the lid later.
        lid_held = res.part
        feature_held = res.feature
        s.note(lid_opened=True)

    # Phase 3: Extract Block and Place on Pedestal
    with step(r, 'fetch_block') as s:
        # See again to find the block now that the lid is open.
        sc = see(r)
        all_blocks = sc.all('block')
        
        # Identify the block inside the box.
        # It's the small square block (1.9-2.2 cm). 
        # The pedestal (3.2-3.8 cm) is larger.
        # Filter out the pedestal by ID.
        candidates = [b for b in all_blocks if b.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        
        # The block inside is the smallest.
        target_block = min(candidates, key=lambda b: b.length)
        
        # Plan destination: on top of the pedestal.
        dest = place_on(pedestal, target_block)
        
        # Pick and Put.
        held, why = pick_for(r, target_block, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_placed=True)

    # Phase 4: Slide the Lid Closed
    with step(r, 'close_lid') as s:
        # Slide the lid back. -0.1m is enough to hit the end stop.
        res_close = slide(r, lid_held, feature_held, distance=-0.1)
        
        if isinstance(res_close, tuple):
            res, why = res_close
        else:
            res, why = res_close, None
            
        if res is None:
            # We return the failure label, though closing failure 
            # is the last step.
            return s.fail(why if why else 'close_failed')
        
        s.note(lid_closed=True)

    return None

