from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open.
    2. Take the block out and place it on the pedestal.
    3. Slide the lid closed.
    """
    
    # Phase 1: Identify the lid, the box, and the pedestal
    with step(r, 'identify_scene') as s:
        sc = see(r)
        lid = sc.find('lid')
        blocks = sc.all('block')
        
        if lid is None or len(blocks) < 2:
            r.log('perception_failure', lid=lid is not None, blocks_count=len(blocks))
            return s.fail('perception')
            
        # The box is the largest block; the pedestal is the other block visible at the start
        # Box: ~11x9 cm, Pedestal: ~3.5x3.5 cm
        box = max(blocks, key=lambda b: b.length * b.width)
        pedestal = min(blocks, key=lambda b: b.length * b.width)
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, lid_id=lid.id)

    # Phase 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # Find the knob on the lid
        prots = protrusions(lid)
        if not prots:
            return s.fail('perception')
        knob = prots[0]
        
        # Slide the lid open. It opens 7.8-8.6 cm; distance 0.09 should reach the stop.
        res_open, why = slide(r, lid, knob, distance=0.09)
        if why:
            return s.fail(why)
        
        # Save the moved distance and the feature for closing
        moved_dist = res_open.moved
        knob_open = res_open.feature
        s.note(moved_mm=moved_dist * 1000)

    # Phase 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        # Look again to see the block that was hidden
        sc = see(r)
        # The block is the one that is not the box or the pedestal
        block = None
        for b in sc.all('block'):
            if b.id != box.id and b.id != pedestal.id:
                block = b
                break
        
        if block is None:
            return s.fail('perception')
            
        # Plan placement on the pedestal
        # Pedestal is square; place_on puts it in the center
        dest = place_on(pedestal, block)
        
        # Pick the block for that destination
        held, why = pick_for(r, block, dest)
        if why:
            return s.fail(why)
            
        # Place the block on the pedestal
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Slide the lid back by the amount it was opened (plus a small buffer to ensure closure)
        res_close, why = slide(r, lid, knob_open, distance=-(moved_dist + 0.01))
        if why:
            return s.fail(why)
        
        s.note(closed_mm=res_close.moved * 1000)

    return None

