from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    """

    # Phase 1: Identify scene components
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # The box might be seen as a 'block' or a 'tray' depending on height.
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        
        if lid is None:
            return s.fail('perception')
        
        # Identify box and pedestal
        if tray:
            box = tray
            pedestal = min(all_blocks, key=lambda b: b.length) if all_blocks else None
        else:
            if len(all_blocks) >= 2:
                # Largest block is the box, smallest is the pedestal
                box = max(all_blocks, key=lambda b: b.length)
                pedestal = min(all_blocks, key=lambda b: b.length)
            elif len(all_blocks) == 1:
                # Only pedestal seen; box is merged with lid
                pedestal = all_blocks[0]
                box = None
            else:
                return s.fail('perception')
        
        if pedestal is None:
            return s.fail('perception')

        # Store original knob position for closing later
        original_knob_pos = np.array(lid.center)
        
        # Determine the slide direction (the 'out' direction).
        # If the box is separate, it's the vector from box center to knob.
        # If the box is merged into the lid, use the centroid of the lid's points
        # as the center of the plate (and thus the box).
        if box is not None:
            box_center = np.array(box.center)
        else:
            # centroid of the points P is the center of the plate
            box_center = np.mean(lid.P, axis=0)[:2]
            
        vec_box_to_knob = original_knob_pos - box_center
        slide_dir = vec_box_to_knob / np.linalg.norm(vec_box_to_knob)
        
        s.note(lid_id=lid.id, box_id=box.id if box else 'merged', pedestal_id=pedestal.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Lid opens approx 8cm. Target 8.5cm to ensure it's clear.
        # Use the slide_dir determined from the box/plate center.
        open_pos = original_knob_pos + slide_dir * 0.085
        place_open = place_at(open_pos, z=lid.top)
        
        held, why = pick_for(r, lid, place_open)
        if why:
            return s.fail(why)
        
        # The lid must slide along the rails; we use move_line to maintain the grip orientation.
        tcp_open = held.tcp_for(place_open)
        r.move_line(tcp_open, R=held.plan.R, T=2.0)
        
        # Release and rise without lifting the lid off the rails.
        let_go(r, held, up=0.03)
        s.note(open_pos=open_pos)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block to fetch is the one that is neither the box nor the pedestal.
        # We can find the one nearest to the box center that isn't a known part.
        box_center = np.array(box.center) if box else np.mean(lid.P, axis=0)[:2]
        
        # Filter out box and pedestal from the blocks
        block_candidates = [b for b in sc.all('block') 
                           if b.id != pedestal.id and (box is None or b.id != box.id)]
        
        if not block_candidates:
            return s.fail('perception')
        
        # The block is the one inside the box (nearest to box_center).
        fetched_block = min(block_candidates, key=lambda b: np.linalg.norm(np.array(b.center) - box_center))
            
        # Destination: top of the pedestal.
        dest = place_on(pedestal, fetched_block)
        
        # Pick for the destination to ensure reachability.
        held, why = pick_for(r, fetched_block, dest)
        if why:
            return s.fail(why)
            
        # Place the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        current_lid = sc.find('lid')
        if current_lid is None:
            return s.fail('perception')
            
        # Close to the original knob position.
        place_closed = place_at(original_knob_pos, z=current_lid.top)
        
        held, why = pick_for(r, current_lid, place_closed)
        if why:
            return s.fail(why)
        
        # Slide back along the rails.
        tcp_closed = held.tcp_for(place_closed)
        r.move_line(tcp_closed, R=held.plan.R, T=2.0)
        
        let_go(r, held, up=0.03)
        s.note(closed_pos=original_knob_pos)

    return None
