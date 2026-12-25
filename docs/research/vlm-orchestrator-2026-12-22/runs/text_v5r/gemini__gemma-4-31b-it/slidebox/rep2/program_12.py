from lib5 import *
import numpy as np
from collections import namedtuple

# Define a Rec-like namedtuple for protrusions to avoid ValueError when lid is kind 'lid'
Protrusion = namedtuple('Protrusion', ['center', 'base', 'normal', 'az', 'reach', 'width', 'top', 'bottom', 'z', 'xyz', 'n'])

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
        
        # The box might be seen as a 'rack' or a 'block'.
        # It is the largest part in the scene besides the lid.
        all_parts = sc.parts
        # Filter for potential box candidates (large parts)
        box_candidates = [p for p in all_parts if p.kind in ('rack', 'block') and p.length > 0.1]
        box = box_candidates[0] if box_candidates else None
        
        if lid is None or box is None:
            # If lid not found as 'lid', it might be a 'block' with a knob.
            lid = sc.find('block', exclude=[box] if box else [])
            if lid is None:
                return s.fail('perception')
        
        # The pedestal is a small block (3.2-3.8 cm).
        # It is the smallest block visible at the start.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        # Filter out the box from pedestal search
        pedestal_candidates = [b for b in all_blocks if b != box]
        if not pedestal_candidates:
            return s.fail('perception')
        pedestal = min(pedestal_candidates, key=lambda b: b.length)
        s.note(pedestal_id=pedestal.id, box_id=box.id if box else None)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Determine the feature to slide.
        feature = None
        if lid.kind == 'lid':
            # Lid kind has a .knob attribute, but slide() needs a protrusion Rec.
            # Construct a manual protrusion Rec based on the knob.
            knob = lid.knob
            center = knob.center
            top = knob.top
            bottom = knob.base_top
            reach = top - bottom
            z = (top + bottom) / 2
            xyz = np.r_[center, z]
            
            # The sliding direction (normal) is from the box center to the knob center.
            # The box center is reliable for the direction of the slide.
            box_center = box.center if box else np.array([0, 0])
            normal = center - box_center
            normal = normal / np.linalg.norm(normal)
            
            # base is the point where the knob leaves the lid face.
            base = center - normal * (reach * 0.5) # Approximate
            
            feature = Protrusion(
                center=center, base=base, normal=normal, 
                az=np.arctan2(normal[1], normal[0]), 
                reach=reach, width=knob.radius * 2, 
                top=top, bottom=bottom, z=z, xyz=xyz, n=None
            )
        else:
            # If it's a block, use the library's protrusion detector.
            knobs = protrusions(lid)
            if not knobs:
                return s.fail('perception')
            feature = knobs[0]

        # Slide the lid open. Distance 0.09m is enough to hit the end stop (max 8.6cm).
        res_open = slide(r, lid, feature, distance=0.09)
        
        if isinstance(res_open, tuple):
            res, why = res_open
        else:
            res, why = res_open, None
            
        if res is None:
            return s.fail(why if why else 'slide_failed')
        
        # Update lid and feature for closing.
        current_lid = res.part
        current_feature = res.feature
        s.note(lid_opened=True)

    # Phase 3: Fetch the block and place it on the pedestal
    with step(r, 'fetch_block') as s:
        sc = see(r)
        all_blocks = sc.all('block')
        
        # The block inside is the smallest block (1.9-2.2 cm).
        # Pedestal (3.2-3.8 cm) and Box (10.5-11.5 cm) are larger.
        # Exclude known pedestal and box by ID.
        candidates = [b for b in all_blocks if b.id != pedestal.id and b != box]
        if not candidates:
            return s.fail('perception')
        
        target_block = min(candidates, key=lambda b: b.length)
        
        # Plan and execute the move to the pedestal.
        dest = place_on(pedestal, target_block)
        held, why = pick_for(r, target_block, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_placed=True)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Slide the lid back. -0.1m is enough to close it fully.
        res_close = slide(r, current_lid, current_feature, distance=-0.1)
        
        if isinstance(res_close, tuple):
            res, why = res_close
        else:
            res, why = res_close, None
            
        if res is None:
            # Closing failure is less critical but we record it.
            return s.fail(why if why else 'close_failed')
        
        s.note(lid_closed=True)

    return None
