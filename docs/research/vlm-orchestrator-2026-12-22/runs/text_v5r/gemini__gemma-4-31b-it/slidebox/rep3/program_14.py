from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid, the box (under the lid), and the pedestal.
    2. Use the knob to slide the lid open.
    3. Find the target block hidden inside the box.
    4. Move the target block onto the pedestal.
    5. Slide the lid closed.
    """

    # 1. Initial Look: Identify scene parts
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box is the part the lid is sitting on.
        box = lid.on
        if box is None:
            # Fallback: identify the box as the block closest to the lid's center
            box = sc.find('block', near=lid.center)
            
        if box is None:
            return s.fail('perception')
            
        # The pedestal is the block that is NOT the box.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
            
        # Find the knob for sliding.
        # Lid has a box record (top face), so protrusions() works.
        knobs = protrusions(lid)
        if not knobs:
            return s.fail('perception')
        knob_feature = knobs[0]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Slide the lid open. 0.1m is sufficient to hit the end stop (~8cm).
        res_open = slide(r, lid, knob_feature, 0.1)
        if res_open is None:
            return s.fail('unreachable')
        
        # Track the knob's new position for closing.
        last_knob = res_open.feature
        dist_moved = res_open.moved

    # 3. Identify and pick the target block
    with step(r, 'get_block') as s:
        sc = see(r)
        # The target block should now be visible inside the box.
        # It is the block that is neither the box nor the pedestal.
        target_block = sc.find('block', exclude=[box, pedestal])
        if target_block is None:
            return s.fail('perception')
            
        # Goal: Stand the block on the pedestal.
        dest_block = place_on(pedestal, target_block)
        
        # Pick the block high enough to clear the box walls.
        # pads_above=0.03 ensures we grip the block near its top.
        held_block, why = pick_for(r, target_block, dest_block, pads_above=0.03)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest_block)
        if why_put:
            return s.fail(why_put)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')

        # Push the lid closed by reversing the distance it moved.
        # Adding a small offset (1cm) to ensure it reaches the closed stop.
        res_close = slide(r, lid_now, last_knob, -(dist_moved + 0.01))
        if res_close is None:
            return s.fail('unreachable')

    return None

