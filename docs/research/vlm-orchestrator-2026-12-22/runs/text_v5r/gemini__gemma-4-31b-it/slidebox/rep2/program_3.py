from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed.
    
    Engineering choices:
    - Use `slide(r, box, feature, ...)` where the box is the 'cabinet' and the knob is the 'drawer handle'.
    - The lid is seen as kind 'lid', and based on API experience, `protrusions` works on 'block' kinds.
    - We identify the box as the largest block and the pedestal as the small block.
    - We find the lid's knob via `lid.knob` and use it to identify the correct protrusion on the box.
    """
    
    # Phase 1: Identify initial scene components
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        blocks = sc.all('block')
        
        if lid is None or len(blocks) < 2:
            r.log('perception_failure', lid=lid is not None, blocks_count=len(blocks))
            return s.fail('perception')
        
        # The box is the largest block (~11cm), the pedestal is the smallest (~3.5cm)
        box = max(blocks, key=lambda b: b.length * b.width)
        pedestal = min(blocks, key=lambda b: b.length * b.width)
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, lid_id=lid.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Based on API: slide needs a feature from protrusions(part).
        # The lid is a 'lid' kind and doesn't have a .box, so protrusions(lid) fails.
        # We treat the box as the container and the knob as the protruding handle.
        box_prots = protrusions(box)
        if not box_prots:
            # Fallback: if not seen as protrusion of box, maybe it's seen as block now?
            # But the crash showed it's a 'lid' kind.
            return s.fail('perception')
        
        # Find the protrusion closest to the lid's known knob center.
        knob_center = lid.knob.center
        knob_feature = min(box_prots, key=lambda p: np.linalg.norm(np.array(p.center) - np.array(knob_center)))
        
        # Slide the lid open. 0.09m is sufficient to hit the end stop (~8cm).
        res_open, why = slide(r, box, knob_feature, distance=0.09)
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
        
        # The fetched block is the smallest of all visible blocks (~2cm).
        try:
            # Filter out the pedestal (known id) to find the block.
            blocks_excluding_pedestal = [b for b in current_blocks if b.id != pedestal.id]
            if not blocks_excluding_pedestal:
                return s.fail('perception')
            
            # The smallest block remaining is the one we want.
            fetched_block = min(blocks_excluding_pedestal, key=lambda b: b.length * b.width)
        except ValueError:
            return s.fail('perception')
            
        # Destination: top of the pedestal.
        dest = place_on(pedestal, fetched_block)
        
        # Pick and place.
        held, why = pick_for(r, fetched_block, dest)
        if why:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Slide the lid back by the amount it was opened + buffer.
        res_close, why = slide(r, box, knob_open_feature, distance=-(moved_dist + 0.01))
        if why:
            return s.fail(why)
        
        s.note(closed_mm=res_close.moved * 1000)

    return None
