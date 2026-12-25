from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid of a box open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    """

    # Step 1: Initial Perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        
        # The lid is usually the part the knob sits on.
        if knob is not None:
            lid = knob.on
        else:
            # Fallback: the lid might be detected as a 'lid' kind immediately
            lid = sc.find('lid')
            if lid is not None:
                # If it's a 'lid' kind, we can use it directly for picking
                # but we need to find the knob's center for logic.
                knob = lid
        
        if lid is None:
            return s.fail('perception')
        
        # The pedestal is a block on the table.
        # We find the smallest block that isn't the lid/box.
        pedestal = sc.find('block', exclude=[lid])
        if pedestal is None:
            return s.fail('perception')
        
        # Store initial knob center to close it later.
        # If it's a 'knob' kind, center is the knob center. 
        # If it's a 'lid' kind, center is also the knob center.
        orig_knob_center = np.array(knob.center)
        # reference height for the knob
        z_knob_ref = knob.top if knob.kind == 'knob' else lid.knob['top']

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Recalculate scene to be fresh
        sc = see(r)
        knob = sc.find('knob') or sc.find('lid')
        lid = sc.find('lid') or (knob.on if knob else None)
        if knob is None or lid is None:
            return s.fail('perception')

        # Determine slide direction: knob is near the end that slides out.
        # Vector from lid center to knob center, projected onto lid axis.
        # The lid slides along its axis.
        diff = np.array(knob.center) - np.array(lid.center)
        dir_vec = lid.axis if np.dot(diff, lid.axis) > 0 else -lid.axis
        
        # Slide distance: 7.8-8.6 cm. 8.2 cm is a safe middle.
        # Using a slightly shorter distance than 9cm to avoid unreachable errors.
        open_xy = np.array(knob.center) + dir_vec * 0.082
        
        # Place at the destination.
        dest_open = place_at(open_xy, z=z_knob_ref, hover=z_knob_ref + 0.05)
        
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside
    with step(r, 'fetch_block') as s:
        sc = see(r)
        
        # The block inside is usually the smallest block.
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # Exclude the pedestal and any part that looks like the box.
        # The block is approx 2cm, pedestal 3.5cm, box 11cm.
        candidates = [b for b in blocks if b.id != pedestal.id and b.length < 0.05]
        if not candidates:
            return s.fail('perception')
        
        block = min(candidates, key=lambda p: p.length)
        
        # Destination is on top of the pedestal.
        dest_block = place_on(pedestal, block)
        
        # Pick the block. Use 'top' grasp to clear the box walls.
        held, why = pick_for(r, block, dest_block, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again. It might have changed kind to 'lid'.
        knob = sc.find('knob') or sc.find('lid')
        if knob is None:
            return s.fail('perception')
        
        # Destination is the original position.
        dest_closed = place_at(orig_knob_center, z=z_knob_ref, hover=z_knob_ref + 0.05)
        
        held, why = pick_for(r, knob, dest_closed)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None
