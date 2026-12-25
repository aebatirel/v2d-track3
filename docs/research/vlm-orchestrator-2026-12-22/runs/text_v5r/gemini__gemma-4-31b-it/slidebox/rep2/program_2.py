from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Identify the block inside the box and the pedestal beside it.
    3. Move the block from the box to the pedestal.
    4. Slide the lid closed.
    """
    
    # Phase 1: Identify initial scene components
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # The pedestal is a small square block on the table.
        # The box might be perceived as a 'block' or might be hidden by the lid.
        # We find all blocks and assume the smallest is the pedestal.
        blocks = sc.all('block')
        if lid is None or not blocks:
            r.log('perception_failure', lid=lid is not None, blocks_count=len(blocks))
            return s.fail('perception')
        
        # The pedestal is the smallest block visible at the start.
        # Box is ~11x9, Pedestal is ~3.5x3.5.
        pedestal = min(blocks, key=lambda b: b.length * b.width)
        
        # Keep track of the box id if it was seen, to avoid confusing it with the fetched block.
        box_id = None
        for b in blocks:
            if b.id != pedestal.id:
                # The box is significantly larger than the pedestal.
                if b.length > 0.08:
                    box_id = b.id
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id, box_id=box_id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Find the knob on the lid for sliding.
        prots = protrusions(lid)
        if not prots:
            return s.fail('perception')
        knob = prots[0]
        
        # Slide the lid open. It opens 7.8-8.6 cm. 0.09m ensures it hits the end stop.
        res_open, why = slide(r, lid, knob, distance=0.09)
        if why:
            return s.fail(why)
        
        # Save the actual distance moved and the feature's updated position for closing.
        moved_dist = res_open.moved
        knob_open = res_open.feature
        s.note(moved_mm=moved_dist * 1000)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block that was hidden inside the box.
        sc = see(r)
        current_blocks = sc.all('block')
        
        # The fetched block is the smallest of all visible blocks.
        # Fetched block: ~2.1 cm square. Pedestal: ~3.5 cm square. Box: ~11 cm long.
        try:
            fetched_block = min(current_blocks, key=lambda b: b.length * b.width)
            # Verify it's not the pedestal.
            if fetched_block.id == pedestal.id:
                # If the smallest is the pedestal, the fetched block might not have been seen.
                return s.fail('perception')
        except ValueError:
            return s.fail('perception')
            
        # Destination is the top of the pedestal.
        # place_on handles centering.
        dest = place_on(pedestal, fetched_block)
        
        # Pick the block for that destination.
        held, why = pick_for(r, fetched_block, dest)
        if why:
            return s.fail(why)
            
        # Place the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Slide the lid back by the amount it was opened.
        # Adding 0.01m buffer to ensure it reaches the fully closed position.
        res_close, why = slide(r, lid, knob_open, distance=-(moved_dist + 0.01))
        if why:
            return s.fail(why)
        
        s.note(closed_mm=res_close.moved * 1000)

    return None
