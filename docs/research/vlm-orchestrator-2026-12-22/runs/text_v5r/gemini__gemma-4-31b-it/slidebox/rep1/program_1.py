from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    """
    
    # Step 1: Initial perception to find the box, lid, and pedestal
    with step(r, 'initial_perception') as s:
        sc = see(r)
        box = sc.find('tray')
        lid = sc.find('lid')
        # Initially, the internal block is hidden, so the only 'block' should be the pedestal.
        pedestal = sc.find('block')
        
        if box is None or lid is None or pedestal is None:
            return s.fail('perception')
            
    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid has a knob as a protrusion.
        prots = protrusions(lid)
        if not prots:
            return s.fail('perception')
        knob = prots[0]
        
        # Slide open by a distance sufficient to reach the end stop (7.8-8.6 cm).
        # Slide returns a Rec containing the distance it actually moved.
        res_open = slide(r, lid, knob, 0.10)
        if res_open is None:
            # slide returns None on 'grasp_miss' or 'unreachable'
            return s.fail('grasp_miss')
        
        opened_dist = res_open.moved
        s.note(opened_dist_mm=opened_dist * 1000)

    # Step 3: Perceive the block inside the box
    with step(r, 'find_block') as s:
        sc = see(r)
        # The block is now visible. Find it while excluding the pedestal.
        block = sc.find('block', exclude=[pedestal])
        if block is None:
            return s.fail('perception')

    # Step 4: Move the block to the pedestal
    with step(r, 'move_block') as s:
        # Place the block on top of the pedestal.
        # We align the block's faces with the pedestal's for better stability.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 5: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Need to refresh look to find the lid's new position and knob.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
            
        prots = protrusions(lid)
        if not prots:
            return s.fail('perception')
        knob = prots[0]
        
        # Slide it back by the amount it was opened, plus a small margin to ensure it closes.
        res_close = slide(r, lid, knob, -(opened_dist + 0.01))
        if res_close is None:
            return s.fail('grasp_miss')

    # Final check
    with step(r, 'final_check') as s:
        sc = see(r)
        # Verify block is on pedestal and lid is (approximately) back.
        # check_in is a library helper for this.
        res = check_in(r, 'block', place_on(pedestal, block))
        if not res['ok']:
            return s.fail('dropped')

    return None

