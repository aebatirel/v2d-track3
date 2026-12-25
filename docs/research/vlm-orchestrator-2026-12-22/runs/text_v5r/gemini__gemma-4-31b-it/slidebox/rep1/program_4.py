from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Pick the block that stands inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed again.
    
    Constraints:
    - Do not drag the box (move < 15mm).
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
                # One is the pedestal, one is the lid. The lid should have a knob.
                # In the simulation, the lid usually has a different shape or a knob protrusion.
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
        # The slide function needs a 'feature' Rec.
        # If the part is typed as 'lid', protrusions() fails because it needs a 'box' record.
        # We create a mock feature using the lid's attributes.
        if lid.kind == 'lid':
            # lid.center is the knob's center. lid.axis is the long axis of the lid.
            # We try the long axis as the normal (direction of slide).
            feature = Rec(center=lid.center, normal=lid.axis, 
                          base=lid.center, az=0, reach=0.02, width=0.02, 
                          top=lid.top, bottom=0, z=lid.top, n=[])
        else:
            # lid.kind == 'block', protrusions should work.
            try:
                prots = protrusions(lid)
                if not prots:
                    return s.fail('perception')
                feature = prots[0]
            except (ValueError, TypeError):
                return s.fail('perception')
        
        # The lid slides out over one end. Since we don't know which end,
        # we try sliding in the direction of feature.normal.
        # If it barely moves (hits the stop immediately because we're pushing 'in'),
        # we flip the normal and try again.
        res_open = slide(r, lid, feature, 0.10)
        if res_open is None:
            return s.fail('grasp_miss')
        
        if abs(res_open.moved) < 0.01:
            # Flip the direction and try again.
            feature.normal = -feature.normal
            res_open = slide(r, lid, feature, 0.10)
            if res_open is None:
                return s.fail('grasp_miss')
        
        opened_dist = res_open.moved
        s.note(opened_dist_mm=opened_dist * 1000)
        # Update the feature with the current seen position for the closing step.
        final_feature = res_open.feature

    # Step 3: Perceive the block inside the box.
    with step(r, 'find_block') as s:
        sc = see(r)
        # Find the block that is not the pedestal.
        block = sc.find('block', exclude=[pedestal])
        if block is None:
            return s.fail('perception')

    # Step 4: Move the block to the pedestal.
    with step(r, 'move_block') as s:
        # Goal: place the block upright on top of the pedestal, aligned with its faces.
        # Pedestal is a square block, so we use its box yaw.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # Use 'at=top' to grasp the block near the top, ensuring the gripper fingers 
        # are inside the box walls (which are ~4.8cm tall).
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 5: Slide the lid closed.
    with step(r, 'close_lid') as s:
        # We use the feature from the end of the opening slide.
        # Slide it back by the distance it was opened, plus a small margin.
        close_dist = -opened_dist - 0.01
        res_close = slide(r, lid, final_feature, close_dist)
        if res_close is None:
            return s.fail('grasp_miss')

    # Final verification
    with step(r, 'final_check') as s:
        sc = see(r)
        # verify the block is on the pedestal
        res = check_in(r, 'block', place_on(pedestal, block))
        if not res['ok']:
            return s.fail('dropped')

    return None

