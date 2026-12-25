from lib5 import *

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Pick the block that stands inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    """
    
    # Step 1: Initial perception to find the lid and the pedestal.
    # The box itself may be merged with the lid by the 'see' function
    # because the lid covers its top, so we search for the lid and the block.
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        # At the start, the internal block is hidden. The only 'block' should be the pedestal.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
            
    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        # The knob on the lid is used to slide it.
        # 'protrusions' requires a part with a 'box' attribute.
        # While the API lists 'lid' and 'block' separately, 'lid' has a flat plate
        # which may be fitted with a 'box' by the library.
        try:
            prots = protrusions(lid)
        except (ValueError, TypeError):
            # If protrusions() fails on a 'lid' kind, we fallback to manual feature construction.
            # The knob is at lid.knob.center. The slide direction is lid.axis.
            # We construct a Rec compatible with the 'slide' function's expectations.
            from collections import namedtuple
            Feature = namedtuple('Feature', ['center', 'base', 'normal', 'az', 'reach', 'width', 'top', 'bottom', 'z', 'xyz', 'n'])
            # The knob's normal for sliding is the lid's long axis.
            # We try lid.axis as the normal.
            knob = Feature(
                center=lid.center, 
                base=lid.center, 
                normal=lid.axis, 
                az=lid.az, 
                reach=0.02, 
                width=0.02, 
                top=lid.top, 
                bottom=lid.knob.base_top, 
                z=(lid.top + lid.knob.base_top)/2, 
                xyz=np.r_[lid.center, (lid.top + lid.knob.base_top)/2], 
                n=None
            )
        else:
            if not prots:
                return s.fail('perception')
            knob = prots[0]
        
        # Slide the lid open. We use a distance larger than the max slide (8.6cm).
        # If the chosen normal is 'inward', the slide will stop immediately at the end stop.
        res_open = slide(r, lid, knob, 0.10)
        if res_open is None:
            return s.fail('grasp_miss')
        
        # If it didn't move, the normal was pointing the wrong way. Try the opposite.
        if res_open.moved < 0.01:
            # Re-calculate the opposite normal if it was a manual feature, 
            # or rely on slide's internal logic if it's a library feature.
            # For a library feature, we just flip the distance.
            res_open = slide(r, lid, knob, -0.10)
            if res_open is None:
                return s.fail('grasp_miss')
        
        opened_dist = res_open.moved
        s.note(opened_dist_mm=opened_dist * 1000)

    # Step 3: Perceive the block inside the box.
    with step(r, 'find_block') as s:
        sc = see(r)
        # The block is now visible. Find it while excluding the pedestal.
        block = sc.find('block', exclude=[pedestal])
        if block is None:
            return s.fail('perception')

    # Step 4: Move the block to the pedestal.
    with step(r, 'move_block') as s:
        # Place the block on top of the pedestal, aligned with its faces.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 5: Slide the lid closed.
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
            
        try:
            prots = protrusions(lid)
            knob = prots[0] if prots else None
        except (ValueError, TypeError):
            knob = None # Use the same logic as Step 2
            
        if knob is None:
            # Re-construct the manual feature using the current lid state.
            from collections import namedtuple
            Feature = namedtuple('Feature', ['center', 'base', 'normal', 'az', 'reach', 'width', 'top', 'bottom', 'z', 'xyz', 'n'])
            knob = Feature(
                center=lid.center, base=lid.center, normal=lid.axis, az=lid.az, 
                reach=0.02, width=0.02, top=lid.top, bottom=lid.knob.base_top, 
                z=(lid.top + lid.knob.base_top)/2, xyz=np.r_[lid.center, (lid.top + lid.knob.base_top)/2], n=None
            )

        # Slide it back by the amount it was opened, plus a margin to ensure it closes.
        # We use the sign opposite to the one that opened it.
        close_dist = -0.10 if opened_dist > 0 else 0.10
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
