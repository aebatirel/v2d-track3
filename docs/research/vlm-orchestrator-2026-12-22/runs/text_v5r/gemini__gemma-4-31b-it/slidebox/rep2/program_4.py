from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed.
    
    Engineering choices:
    - The lid is recognized as kind 'lid'.
    - The box is either the part the lid is 'on' (lid.on) or the largest block.
    - The pedestal is the smallest block seen.
    - Use the `slide` API on the lid using its knob as the protrusion.
    - Use `place_on` to place the fetched block on the pedestal.
    """
    
    # Phase 1: Identify initial scene components
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box is likely lid.on (since it's a stack), or the largest block.
        box = lid.on
        blocks = sc.all('block')
        
        if box is None:
            if not blocks:
                return s.fail('perception')
            box = max(blocks, key=lambda b: b.length * b.width)
            
        # The pedestal is the smallest block that is not the box.
        others = [b for b in blocks if b != box]
        if not others:
            # If the box was lid.on and not in blocks, and only one block is seen, it's the pedestal.
            if len(blocks) == 1:
                pedestal = blocks[0]
            else:
                return s.fail('perception')
        else:
            pedestal = min(others, key=lambda b: b.length * b.width)
            
        s.note(lid_id=lid.id, box_id=box.id if box else 'None', pedestal_id=pedestal.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Get the knob protrusion from the lid.
        # Protrusions require a .box record. Most parts in the simulation have one if they are rectangular.
        try:
            lid_prots = protrusions(lid)
        except ValueError:
            # If protrusions() fails, we can't slide.
            return s.fail('perception')
            
        if not lid_prots:
            return s.fail('perception')
        
        # The knob is the most prominent protrusion on the lid.
        # Based on task description, the knob is a round protrusion.
        knob_feature = lid_prots[0]
        
        # Slide the lid open. 0.1m is enough to reach the end stop (~8cm).
        res_open, why = slide(r, lid, knob_feature, distance=0.1)
        if why:
            return s.fail(why)
        
        moved_dist = res_open.moved
        knob_open_feature = res_open.feature
        s.note(moved_mm=moved_dist * 1000)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to find the block that was hidden inside the box.
        sc = see(r)
        current_blocks = sc.all('block')
        
        # The fetched block is the smallest block that isn't the pedestal.
        try:
            # Filter out the pedestal and the box (if seen as block).
            candidates = [b for b in current_blocks if b.id != pedestal.id and b != box]
            if not candidates:
                # Fallback: just look for the smallest block that isn't the pedestal.
                candidates = [b for b in current_blocks if b.id != pedestal.id]
                if not candidates:
                    return s.fail('perception')
            
            fetched_block = min(candidates, key=lambda b: b.length * b.width)
        except ValueError:
            return s.fail('perception')
            
        # Destination: top of the pedestal.
        dest = place_on(pedestal, fetched_block)
        
        # Pick the block for the destination.
        held, why = pick_for(r, fetched_block, dest)
        if why:
            return s.fail(why)
            
        # Place it on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Slide the lid back by the amount it was opened plus a small buffer to ensure it's closed.
        res_close, why = slide(r, lid, knob_open_feature, distance=-(moved_dist + 0.01))
        if why:
            return s.fail(why)
        
        s.note(closed_mm=res_close.moved * 1000)

    return None

