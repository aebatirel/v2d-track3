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
    
    # Step 1: Initial perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The knob is the most distinct feature to start with.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # The knob sits on the lid/box assembly.
        box_with_lid = knob.on
        if box_with_lid is None:
            box_with_lid = sc.find('block', near=knob.center)
            if box_with_lid is None:
                return s.fail('perception')
        
        # The pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box_with_lid])
        if pedestal is None:
            return s.fail('perception')
            
        # Determine the slide direction.
        # The lid slides along the box's long axis (box_with_lid.axis).
        # We pull the knob away from the box centre along this axis.
        box_axis = box_with_lid.axis
        to_knob = np.array(knob.center) - np.array(box_with_lid.center)
        if np.dot(box_axis, to_knob) < 0:
            slide_dir = -box_axis
        else:
            slide_dir = box_axis

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Create a manual feature Rec for the knob. 
        # We use the knob's provided measurements to ensure the grasp is accurate.
        # slide() expects the 'normal' to be the direction of the slide.
        knob_top = knob.top
        knob_base = knob.grip['base'] if hasattr(knob, 'grip') else knob_top - 0.02
        knob_width = knob.grip['thickness'] if hasattr(knob, 'grip') else 0.02
        
        feature = Rec(
            center=knob.center,
            base=knob.center, 
            normal=slide_dir,
            az=knob.az if hasattr(knob, 'az') else 0,
            reach=knob.grip['length'] if hasattr(knob, 'grip') else 0.02,
            width=knob_width,
            top=knob_top,
            bottom=knob_base,
            z=(knob_top + knob_base) / 2,
            xyz=knob.xyz,
            n=knob.P if hasattr(knob, 'P') else []
        )
        
        # Slide the lid open. It slides ~8cm.
        res, why = slide(r, box_with_lid, feature, distance=0.09)
        if res is None:
            return s.fail(why)
        
        lid = res.part
        feature_opened = res.feature
        opened_dist = res.moved
        s.note(opened_dist=opened_dist)

    # Step 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block now that the lid is open.
        sc = see(r)
        
        cur_box = sc.get(box_with_lid)
        cur_pedestal = sc.get(pedestal)
        cur_lid = sc.get(lid)
        
        if cur_box is None or cur_pedestal is None:
            return s.fail('perception')
            
        # The block is a small part inside the box. 
        # Search for a 'block' first; if that fails, search for any part (it might be too small for 'block' filter).
        block = sc.find('block', near=cur_box.center, exclude=[cur_box, cur_lid, cur_pedestal])
        if block is None:
            block = sc.find(None, near=cur_box.center, exclude=[cur_box, cur_lid, cur_pedestal])
        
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
            # If lid merged back into box, use box_with_lid.
            cur_lid = sc.get(box_with_lid)
            if cur_lid is None:
                return s.fail('perception')
        
        # Slide the lid back to close it using the distance it was actually moved.
        res, why = slide(r, cur_lid, feature_opened, distance=-opened_dist)
        if res is None:
            s.note(close_failed=why)

    return None

