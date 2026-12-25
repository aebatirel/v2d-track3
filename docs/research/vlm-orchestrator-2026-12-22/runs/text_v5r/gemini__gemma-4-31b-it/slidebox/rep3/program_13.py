from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid, the box (the block the lid is on), and the pedestal.
    2. Determine the slide direction of the lid.
    3. Slide the lid open using the knob.
    4. Identify the hidden block.
    5. Place the block on the pedestal.
    6. Slide the lid closed again.
    """

    # Helper to create a Rec-like object for the slide primitive
    class Rec:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    # 1. Initial Look: Find lid and pedestal
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        # Pedestal is a block. The box is also a block (the one the lid is on).
        # We identify the pedestal as the block not supporting the lid.
        all_blocks = sc.all('block')
        if lid is None or len(all_blocks) < 1:
            return s.fail('perception')
        
        # Identify the box as the block the lid is on.
        box = lid.on
        if box is None:
            # Fallback: the largest block is likely the box.
            box = all_blocks[0]
            
        # The pedestal is the block that is NOT the box.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            # If we only see one block, it might be the pedestal and the box is missing.
            # Or the pedestal is just not seen yet.
            return s.fail('perception')

    # 2. Determine Slide Direction
    # The lid slides out over the end the knob is near.
    # The lid's 'center' is the knob centre.
    # The slide direction is generally from the box center toward the knob.
    with step(r, 'calc_slide_dir') as s:
        # Vector from box center to lid knob center.
        diff = np.array(lid.center) - np.array(box.center)
        slide_dir = diff / np.linalg.norm(diff)
        
        # Project this onto the lid's axis to ensure it's perfectly aligned with the rails.
        # axis is the long side of the lid.
        proj = np.dot(slide_dir, lid.axis)
        normal = proj * lid.axis
        
        # Create a fake protrusion record for the knob.
        # slide() expects a Rec with these fields.
        fake_knob = Rec(
            center=lid.center,
            base=lid.center,
            normal=normal,
            az=np.arctan2(normal[1], normal[0]),
            reach=0.02,
            width=0.02,
            top=lid.top,
            bottom=lid.knob.base_top,
            z=lid.knob.base_top,
            xyz=np.r_[lid.center, lid.knob.base_top],
            n=None
        )

    # 3. Open the lid
    with step(r, 'open_lid') as s:
        # Pull the lid open. A distance of 0.1m ensures it hits the end stop.
        res_open = slide(r, lid, fake_knob, 0.1)
        if res_open is None:
            return s.fail('unreachable')
        
        # Update the feature position for closing.
        last_knob = res_open.feature

    # 4. Identify and pick the target block
    with step(r, 'get_block') as s:
        sc = see(r)
        # Target block is the one that is not the pedestal and not the box.
        target_block = sc.find('block', exclude=[pedestal, box])
        if target_block is None:
            return s.fail('perception')
            
        # Destination: on top of the pedestal.
        dest_block = place_on(pedestal, target_block)
        
        # Pick the block and place it.
        held_block, why = pick_for(r, target_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest_block)
        if why_put:
            return s.fail(why_put)

    # 5. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')

        # Push the lid closed. Distance -0.1m ensures it hits the back stop.
        res_close = slide(r, lid_now, last_knob, -0.1)
        if res_close is None:
            return s.fail('unreachable')

    return None

