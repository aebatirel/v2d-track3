from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open using its knob.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    """
    
    # Step 1: Initial perception to identify box, lid, and pedestal
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The knob is a reliable starting point.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # The lid is the part the knob is sitting on.
        lid = knob.on
        if lid is None:
            # If the library doesn't see the lid as the base, find the block it's most likely on
            lid = sc.find('block', near=knob.center, exclude=[])
            if lid is None:
                return s.fail('perception')
            
        # Find blocks: the box and the pedestal.
        # At the start, only these two blocks (and maybe the lid) are visible.
        # box ~11cm, pedestal ~3.5cm.
        blocks = sc.all(kind='block')
        # Exclude lid if it was identified as a block.
        other_blocks = [b for b in blocks if b != lid]
        if len(other_blocks) < 2:
            return s.fail('perception')
        
        # Sort by length: largest is the box, smallest is the pedestal.
        sorted_blocks = sorted(other_blocks, key=lambda b: b.length, reverse=True)
        box = sorted_blocks[0]
        pedestal = sorted_blocks[1]
        
        # Determine slide direction: from the lid centre towards the knob.
        slide_dir = knob.center - lid.center
        norm = np.linalg.norm(slide_dir)
        if norm < 1e-3:
            return s.fail('perception')
        slide_dir /= norm

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The slide function needs a 'feature' (Rec) from protrusions().
        # Since the knob is on top, protrusions(lid) might be empty.
        features = protrusions(lid) if hasattr(lid, 'box') else []
        if features:
            feature = features[0]
        else:
            # Manually construct a feature Rec based on the knob.
            # slide() grasps from above and moves along the feature's normal.
            feature = Rec(
                center=knob.center,
                base=knob.center - slide_dir * 0.01, # Approximate base
                normal=slide_dir,
                az=knob.az if hasattr(knob, 'az') else 0,
                reach=0.02,
                width=0.02,
                top=knob.top,
                bottom=knob.top - 0.02,
                z=knob.top - 0.01,
                xyz=knob.xyz,
                n=knob.P if hasattr(knob, 'P') else []
            )
        
        # Slide the lid open. The lid slides out ~8cm.
        # distance > 0 pulls the feature along its normal.
        res, why = slide(r, lid, feature, distance=0.08)
        if res is None:
            return s.fail(why)
        
        opened_dist = res.moved
        s.note(opened_dist=opened_dist)

    # Step 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to see the block now that the lid is open.
        sc = see(r)
        # Identify the block: it's the one near the box, not the box or pedestal.
        # To be safe, we identify the current parts.
        cur_box = sc.get(box)
        cur_pedestal = sc.get(pedestal)
        cur_lid = sc.get(lid)
        
        if cur_box is None or cur_pedestal is None:
            return s.fail('perception')
            
        # Find the small block (the target).
        block = sc.find('block', near=cur_box.center, exclude=[cur_box, cur_pedestal, cur_lid])
        if block is None:
            return s.fail('perception')
            
        # Goal: Place the block on the pedestal.
        dest = place_on(cur_pedestal, block)
        
        # Pick the block for the destination.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Update lid identity from the latest look.
        sc = see(r)
        cur_lid = sc.get(lid)
        if cur_lid is None:
            return s.fail('perception')
            
        # Slide the lid back by the distance it was opened.
        res, why = slide(r, cur_lid, feature, distance=-opened_dist)
        if res is None:
            # Closing is less critical than the placement, but we report failure if it's severe.
            s.note(close_failed=why)

    return None

