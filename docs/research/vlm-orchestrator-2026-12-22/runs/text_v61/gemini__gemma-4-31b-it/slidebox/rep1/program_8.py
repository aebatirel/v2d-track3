from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid of a box open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    
    Constraints:
    - Box must not move more than 15mm.
    - Lid must be closed within 5mm.
    - Block must be on pedestal (within 10mm and upright).
    """

    # Step 1: Initial Perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob sits on.
        lid = knob.on
        if lid is None:
            # Fallback: find a block near the knob
            lid = sc.find('block', near=knob.center)
            if lid is None:
                return s.fail('perception')
        
        # The pedestal is a block on the table.
        # We exclude the lid and the box (which are usually seen as one 'block').
        pedestal = sc.find('block', exclude=[lid])
        if pedestal is None:
            return s.fail('perception')
        
        # Store the initial position of the knob to close it later.
        orig_knob_center = np.array(knob.center)
        # The reference point for the knob is the middle of its underside.
        z_knob_ref = knob.grip.base

    # Step 2: Slide the lid open
    # The 'slide' helper is for side-knobs. This is a top-knob, so we do it manually.
    with step(r, 'open_lid') as s:
        # Determine slide direction: knob is near the end that slides out.
        # Vector from lid center to knob center, projected onto lid axis.
        dir_vec = lid.axis if np.dot(np.array(knob.center) - np.array(lid.center), lid.axis) > 0 else -lid.axis
        
        # Slide distance: 7.8-8.6 cm. We use 9 cm to ensure it's fully open.
        open_xy = np.array(knob.center) + dir_vec * 0.09
        
        # Create a place at the destination.
        dest_open = place_at(open_xy, z=z_knob_ref)
        
        # Pick the knob for the open destination.
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
            
        # Put the knob at the open position.
        # This moves the lid along the rail.
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside
    with step(r, 'fetch_block') as s:
        sc = see(r)
        
        # The block inside the box is the smallest block.
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # Exclude the pedestal and the box/lid assembly.
        candidates = [b for b in blocks if b.id != pedestal.id and b.id != lid.id]
        if not candidates:
            # If the box/lid was seen as a different ID, filter by size.
            candidates = [b for b in blocks if b.id != pedestal.id]
        
        # The block is 2cm, pedestal 3-4cm, box 11cm.
        block = min(candidates, key=lambda p: p.length)
        
        # Destination is on top of the pedestal.
        dest_block = place_on(pedestal, block)
        
        # Pick the block for the destination. Use 'top' grasp to avoid box walls.
        held, why = pick_for(r, block, dest_block, at='top')
        if held is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again in its current (open) position.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Destination is the original position.
        dest_closed = place_at(orig_knob_center, z=z_knob_ref)
        
        # Pick the knob for the closed destination.
        held, why = pick_for(r, knob, dest_closed)
        if held is None:
            return s.fail(why)
            
        # Put the knob back to close the lid.
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None

