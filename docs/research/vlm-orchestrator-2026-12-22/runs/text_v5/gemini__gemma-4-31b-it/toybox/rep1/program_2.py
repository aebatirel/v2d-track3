from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob.
    2. Place the toy block inside the box.
    3. Put the lid back on, aligned with the box.
    """
    
    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if not lid:
            return s.fail('perception')
        
        # Place lid aside to clear the opening
        # dist=0.15m is generally safe and reachable in this scene
        dest_lid_aside = place_aside(r, lid, dist=0.15)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the toy block into the box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        # Identify the box and the toy block.
        # The box can be detected as either a 'tray' or a 'block'.
        # The toy block is always a 'block' and is much smaller than the box.
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        
        if tray:
            box = tray
            # With a tray present as the box, the remaining block is the toy
            toy_block = sc.find('block')
        else:
            if len(all_blocks) < 2:
                # We need at least two blocks if no tray: one for box, one for toy
                return s.fail('perception')
            # The box is the larger block, the toy is the smaller one
            all_blocks.sort(key=lambda p: p.length * p.width if p.length else 0, reverse=True)
            box = all_blocks[0]
            toy_block = all_blocks[1]
        
        if not box or not toy_block:
            return s.fail('perception')

        # Determine the destination for the block
        if box.kind == 'tray':
            # Use place_in for trays (containers)
            dest_block = place_in(box, toy_block, floor=0.004)
        else: 
            # If the box is a block, we must find its opening
            openings_list = openings(box)
            if not openings_list:
                return s.fail('perception')
            # Largest opening is the top of the box
            dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.02)
        
        # Use at='mid' and check_before_lift=True to improve reliability for small blocks
        held_block, why = pick_for(r, toy_block, dest_block, at='mid', check_before_lift=True)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the lid back on ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        # Box identification again to get current position/yaw
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        if tray:
            box = tray
        else:
            if not all_blocks: return s.fail('perception')
            box = max(all_blocks, key=lambda p: p.length * p.width if p.length else 0)
            
        if not lid or not box:
            return s.fail('perception')
        
        # Determine the box's yaw for alignment
        # If it's a block, use box.box.yaw; if it's a tray, use box.az
        box_yaw = box.box.yaw if box.kind == 'block' else box.az
        
        # The lid is square; aligning its axis with the box's axis allows it to fit
        dest_lid_back = place_on(box, lid, orient=('axis', box_yaw))
        
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True allows the lid's skirt to slide into the box opening
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
