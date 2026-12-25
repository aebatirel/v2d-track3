from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Pick the block that stands inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    
    Constraints:
    - Do not drag the box (move < 15mm, turn < 6deg).
    - The block must be centered and upright on the pedestal.
    - The lid must be fully closed.
    """
    
    # Step 1: Initial perception to identify the lid and the pedestal.
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        pedestal = sc.find('block')
        
        # Handle cases where the lid might be typed as a 'block'
        if lid is None:
            blocks = sc.all('block')
            if len(blocks) >= 2:
                # One is the pedestal, one is the lid. The lid should have a protrusion (the knob).
                for b in blocks:
                    try:
                        if protrusions(b):
                            lid = b
                            # The other block is the pedestal
                            pedestal = next((x for x in blocks if x != lid), pedestal)
                            break
                    except (ValueError, TypeError):
                        continue
        
        if lid is None or pedestal is None:
            return s.fail('perception')
            
    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        try:
            prots = protrusions(lid)
            if not prots:
                return s.fail('perception')
            knob = prots[0]
        except (ValueError, TypeError):
            return s.fail('perception')
        
        # Slide distance: the lid opens between 7.8 and 8.6 cm. 0.10 is sufficient.
        # We try one direction; if the lid doesn't move (hits end stop immediately), try the other.
        res_open = slide(r, lid, knob, 0.10)
        if res_open is None:
            return s.fail('grasp_miss')
        
        # If it barely moved, the normal was pointing the wrong way.
        if abs(res_open.moved) < 0.01:
            res_open = slide(r, lid, knob, -0.10)
            if res_open is None:
                return s.fail('grasp_miss')
        
        opened_dist = res_open.moved
        s.note(opened_dist_mm=opened_dist * 1000)

    # Step 3: Perceive the block inside the box.
    with step(r, 'find_block') as s:
        sc = see(r)
        # The block is now visible. Find the block that is not the pedestal.
        block = sc.find('block', exclude=[pedestal])
        if block is None:
            return s.fail('perception')

    # Step 4: Move the block to the pedestal.
    with step(r, 'move_block') as s:
        # Goal: place the block upright on top of the pedestal, aligned with its faces.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # Use 'at=top' to ensure the gripper descends deep enough into the box 
        # to grasp the block but stays clear of the box's top rim.
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 5: Slide the lid closed.
    with step(r, 'close_lid') as s:
        # Look again to refresh the lid's position and identity.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback search if lid type changed or disappeared
            lid = sc.find('block', exclude=[pedestal])
            if lid is None:
                return s.fail('perception')
        
        try:
            prots = protrusions(lid)
            if not prots:
                return s.fail('perception')
            knob = prots[0]
        except (ValueError, TypeError):
            return s.fail('perception')

        # Slide it back by the distance it was opened, plus a small margin to ensure closure.
        close_dist = -opened_dist - 0.01
        res_close = slide(r, lid, knob, close_dist)
        if res_close is None:
            return s.fail('grasp_miss')

    # Final verification
    with step(r, 'final_check') as s:
        sc = see(r)
        # Check if the block is on the pedestal.
        res = check_in(r, 'block', place_on(pedestal, block))
        if not res['ok']:
            return s.fail('dropped')

    return None
