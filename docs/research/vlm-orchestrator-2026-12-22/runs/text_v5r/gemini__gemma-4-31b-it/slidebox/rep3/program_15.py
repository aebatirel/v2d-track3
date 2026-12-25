from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid (which may include the box assembly) and the pedestal.
    2. Use the knob to slide the lid open.
    3. Identify the target block now visible inside the box.
    4. Move the target block onto the pedestal.
    5. Slide the lid closed.
    """

    # 1. Initial Look: Identify the lid assembly and the pedestal.
    # Based on traces, the box itself is often not seen as a separate block 
    # when the lid is closed, but the lid and pedestal are.
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The pedestal is the only block typically seen initially.
        pedestal = sc.find('block')
        if pedestal is None:
            return s.fail('perception')
        
        # Ensure we found the pedestal and not the box (if the box is seen).
        # The pedestal is smaller than the box.
        blocks = sc.all('block')
        if len(blocks) > 1:
            # Pedestal is smaller than the box (approx 3.5cm vs 11cm).
            # We filter for the one that isn't the huge box.
            pedestal = min(blocks, key=lambda b: b.length * b.width)
            
        # Find the knob for sliding.
        knobs = protrusions(lid)
        if not knobs:
            return s.fail('perception')
        knob_feature = knobs[0]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Slide the lid open. The lid slides out 7.8-8.6 cm. 
        # 0.1m is enough to trigger the end stop.
        res_open = slide(r, lid, knob_feature, 0.1)
        if res_open is None:
            # If slide returns None, it usually means it's unreachable.
            return s.fail('unreachable')
        
        # Record movement and the new feature position for closing.
        last_knob = res_open.feature
        dist_moved = res_open.moved

    # 3. Identify and pick the target block
    with step(r, 'get_block') as s:
        sc = see(r)
        blocks = sc.all('block')
        
        # The blocks now include the pedestal and the target block.
        # The box itself might also be seen now.
        # Target block is the smallest of the remaining blocks.
        target_candidates = [b for b in blocks if b != pedestal]
        if not target_candidates:
            return s.fail('perception')
        
        # target_block is ~2cm square, pedestal ~3.5cm, box ~11x9cm.
        target_block = min(target_candidates, key=lambda b: b.length * b.width)
        
        # Goal: Stand the block on the pedestal.
        dest_block = place_on(pedestal, target_block)
        
        # The target block stands inside the box walls (4.2-4.8cm tall).
        # We must grip it near the top to clear the walls. 
        # The block is 3.0-3.4cm tall, so pads_above=0.03 (3cm) is the top edge.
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
        # Adding a small offset (1cm) to ensure it hits the closed stop.
        res_close = slide(r, lid_now, last_knob, -(dist_moved + 0.01))
        if res_close is None:
            return s.fail('unreachable')

    return None

