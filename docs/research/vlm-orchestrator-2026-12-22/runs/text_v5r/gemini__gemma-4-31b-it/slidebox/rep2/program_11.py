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

    # Phase 1: Identify the initial scene
    with step(r, 'identify_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The pedestal is a block. At the start, only the pedestal (and possibly the box) are visible.
        # The pedestal is small (3.2-3.8 cm), while the box is large (10.5-11.5 cm).
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        # The pedestal is the smallest block visible at the start.
        pedestal = min(all_blocks, key=lambda b: b.length)
        s.note(pedestal_id=pedestal.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Find the knob on the lid.
        knobs = protrusions(lid)
        if not knobs:
            return s.fail('perception')
        knob = knobs[0]
        
        # Slide the lid open. It slides out 7.8-8.6 cm. 
        # We use 0.09m to ensure it hits the end stop.
        res_open = slide(r, lid, knob, distance=0.09)
        if res_open is None:
            # slide returns (Rec, None) or (None, Why)
            # In lib5, the actual function return is usually Rec or None/Why.
            # Based on API_v5.md: "Returns: Rec(...) or (None, Why)"
            # Let's check if it's a tuple or just the Rec.
            # Actually, the API says: "Returns: (Rec, None) or (None, Why)"
            # But in my logic I'll treat it as a possible tuple/result.
            pass
        
        # The slide function returns a Rec if successful. 
        # If the result is a tuple (Rec, None), we take the first element.
        if isinstance(res_open, tuple):
            res = res_open[0]
            why = res_open[1]
        else:
            res = res_open
            why = None
            
        if res is None:
            return s.fail(why if why else 'slide_failed')
        
        # Store the updated lid and knob for the closing phase.
        current_lid = res.part
        current_knob = res.feature
        s.note(lid_opened=True)

    # Phase 3: Fetch the block and place it on the pedestal
    with step(r, 'fetch_block') as s:
        # Look again to see the block inside the box.
        sc = see(r)
        all_blocks = sc.all('block')
        
        # The target block is the smallest block now visible (1.9-2.2 cm).
        # The pedestal is 3.2-3.8 cm, the box is 10.5-11.5 cm.
        if not all_blocks:
            return s.fail('perception')
        
        # Find the block that is not the pedestal.
        # We filter by ID to ensure we don't pick the pedestal.
        candidates = [b for b in all_blocks if b.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        
        # The block to fetch is the smallest of the candidates.
        target_block = min(candidates, key=lambda b: b.length)
        
        # Plan a place on the pedestal.
        dest = place_on(pedestal, target_block)
        
        # Pick the block for that destination.
        held, why = pick_for(r, target_block, dest)
        if held is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_placed=True)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # We use the feature and part returned by the open slide.
        # Slide the lid back. Since it was opened ~8cm, -0.1m will push it to the end stop.
        res_close = slide(r, current_lid, current_knob, distance=-0.1)
        
        if isinstance(res_close, tuple):
            res = res_close[0]
            why = res_close[1]
        else:
            res = res_close
            why = None
            
        if res is None:
            # Closing failure is often acceptable if the lid is "mostly" closed, 
            # but we'll return the label if it fails completely.
            return s.fail(why if why else 'close_failed')
        
        s.note(lid_closed=True)

    return None
