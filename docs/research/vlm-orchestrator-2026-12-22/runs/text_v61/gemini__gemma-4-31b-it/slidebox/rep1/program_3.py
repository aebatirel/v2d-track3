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
    
    # Step 1: Initial perception to identify box-lid assembly and pedestal
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The knob is the most reliable feature to start with.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # The lid is initially seen as part of the box (the block the knob is on).
        # In practice scenes, the knob's 'on' attribute points to the box+lid block.
        box_with_lid = knob.on
        if box_with_lid is None:
            # Fallback: the largest block near the knob.
            box_with_lid = sc.find('block', near=knob.center)
            if box_with_lid is None:
                return s.fail('perception')
        
        # The pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box_with_lid])
        if pedestal is None:
            return s.fail('perception')
            
        # Determine the slide direction.
        # The lid slides out over the end where the knob is.
        # Pulling the knob away from the box centre opens the lid.
        slide_vec = np.array(knob.center) - np.array(box_with_lid.center)
        norm = np.linalg.norm(slide_vec)
        if norm < 1e-3:
            return s.fail('perception')
        slide_dir = slide_vec / norm

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The slide() function requires a feature Rec.
        # Since the knob is on top, we create a manual Rec that slide() can use.
        # slide() grasps from above and moves along the feature's normal.
        feature = Rec(
            center=knob.center,
            base=knob.center, 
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
        
        # Slide the lid open. It slides ~8cm.
        res, why = slide(r, box_with_lid, feature, distance=0.09)
        if res is None:
            return s.fail(why)
        
        # The lid might now be recognized as a separate part.
        lid = res.part
        feature_opened = res.feature
        opened_dist = res.moved
        s.note(opened_dist=opened_dist)

    # Step 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block now that the lid is open.
        sc = see(r)
        
        # Update references to ensure we have the most recent measurements.
        cur_box = sc.get(box_with_lid)
        cur_pedestal = sc.get(pedestal)
        cur_lid = sc.get(lid)
        
        if cur_box is None or cur_pedestal is None:
            return s.fail('perception')
            
        # The target block is a small block near the box center.
        # Exclude the box, lid, and pedestal from search.
        block = sc.find('block', near=cur_box.center, exclude=[cur_box, cur_lid, cur_pedestal])
        if block is None:
            return s.fail('perception')
        
        # Place the block on the pedestal.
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
        # Final look to update the lid's state.
        sc = see(r)
        cur_lid = sc.get(lid)
        if cur_lid is None:
            # If lid was merged back into box, use box_with_lid.
            cur_lid = sc.get(box_with_lid)
            if cur_lid is None:
                return s.fail('perception')
        
        # Slide the lid back to close it.
        # We use the distance it was actually moved.
        res, why = slide(r, cur_lid, feature_opened, distance=-opened_dist)
        if res is None:
            s.note(close_failed=why)

    return None
