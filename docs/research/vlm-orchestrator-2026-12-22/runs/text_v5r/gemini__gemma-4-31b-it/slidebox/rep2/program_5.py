from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    
    Engineering choices:
    - Identify lid and pedestal in the first look.
    - Since 'protrusions' is for 'block' and the lid is 'lid', and a knob on top 
      might not be seen as a side protrusion, we manually construct a 
      protrusion Rec from the lid's knob record to use with the 'slide' API.
    - After opening, look for the hidden block (the smallest block that isn't the pedestal).
    - Place the block on the pedestal using 'place_on'.
    - Slide the lid back to close it.
    """

    # Phase 1: Identify scene components
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        # Pedestal is the block seen at the start.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The 'slide' API needs a 'feature' Rec. Since 'protrusions()' may not 
        # find a knob on the top face of a 'lid', we construct the Rec manually.
        knob = lid.knob
        # Normal is the slide direction: from the lid centre to the knob.
        diff = np.array(knob.center) - np.array(lid.center)
        norm_val = np.linalg.norm(diff)
        if norm_val < 1e-4:
            return s.fail('perception')
        normal = diff / norm_val
        
        # Construct a Rec that mimics a protrusion for the slide API.
        class FeatureRec:
            pass
        
        feature = FeatureRec()
        feature.center = knob.center
        feature.normal = normal
        feature.width = 2 * knob.radius
        feature.top = knob.top
        feature.bottom = knob.base_top
        feature.z = (knob.top + knob.base_top) / 2
        feature.xyz = np.r_[knob.center, feature.z]
        feature.reach = knob.top - knob.base_top
        feature.base = np.array(knob.center) - normal * feature.reach
        feature.az = np.arctan2(normal[1], normal[0])
        feature.n = 100 # dummy
        
        # Slide the lid open. 0.1m is enough to reach the end stop (~8cm).
        res_open, why = slide(r, lid, feature, distance=0.1)
        if why:
            return s.fail(why)
        
        moved_dist = res_open.moved
        # Use the feature returned by slide for closing.
        knob_open_feature = res_open.feature
        s.note(moved_mm=moved_dist * 1000)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block that was hidden.
        sc = see(r)
        # The fetched block is the smallest block that isn't the pedestal.
        current_blocks = sc.all('block')
        candidates = [b for b in current_blocks if b.id != pedestal.id]
        
        if not candidates:
            return s.fail('perception')
            
        fetched_block = min(candidates, key=lambda b: b.length * b.width)
        
        # Destination: top of the pedestal.
        dest = place_on(pedestal, fetched_block)
        
        # Pick the block for the destination.
        held, why = pick_for(r, fetched_block, dest)
        if why:
            return s.fail(why)
            
        # Place it on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Slide the lid back by the amount it was opened plus a small buffer.
        res_close, why = slide(r, lid, knob_open_feature, distance=-(moved_dist + 0.01))
        if why:
            return s.fail(why)
        
        s.note(closed_mm=res_close.moved * 1000)

    return None

