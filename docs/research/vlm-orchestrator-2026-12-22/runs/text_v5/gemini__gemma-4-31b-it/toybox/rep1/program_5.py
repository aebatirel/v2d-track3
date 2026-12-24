from lib5 import *
import math

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Place the toy block inside the box.
    3. Put the lid back on, aligned with the box, without dragging the box.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if not lid:
            return s.fail('perception')
        
        # Place lid aside. 
        # dist=0.15 should be enough to clear the box and toy.
        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # The box might be seen as a 'tray' or a 'block'.
        # The toy block is always a 'block'.
        tray = sc.find('tray')
        blocks = sc.all('block')
        
        if tray:
            box = tray
            # The toy block is the smallest block in the scene
            toy_block = min(blocks, key=lambda p: p.length) if blocks else None
        else:
            if len(blocks) < 2:
                # Need at least two blocks: one for the box and one for the toy
                return s.fail('perception')
            # Sort blocks by size: largest is the box, smallest is the toy
            sorted_blocks = sorted(blocks, key=lambda p: p.length, reverse=True)
            box = sorted_blocks[0]
            toy_block = sorted_blocks[-1]
            
        if toy_block is None:
            return s.fail('perception')
        
        # Determine where the block goes in the box.
        if box.kind == 'tray':
            # Use place_in for trays. 
            # Floor is 4mm (from task description).
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # For blocks, look for the top opening.
            openings_list = openings(box)
            if openings_list:
                # Drop it slightly into the box.
                dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.01)
            else:
                # Fallback to a simple place_at if no opening is seen.
                dest_block = place_at(box.center, z=0.004, hover=box.top + 0.05)
        
        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # The lid was placed aside. On the table, it is likely identified as a 'block'.
        # We find it near the place we put it.
        lid = sc.find('lid')
        if lid is None:
            lid = sc.find('block', near=dest_lid_aside.xy, within=0.06)
        
        # Find the box again.
        tray = sc.find('tray')
        blocks = sc.all('block')
        if tray:
            box = tray
        elif blocks:
            box = max(blocks, key=lambda p: p.length)
        else:
            return s.fail('perception')
            
        if lid is None:
            return s.fail('perception')
        
        # Align the lid with the box's sides to ensure it fits and doesn't drag the box.
        box_yaw = 0.0
        if box.box:
            box_yaw = box.box.yaw
        elif box.axis is not None:
            box_yaw = math.atan2(box.axis[1], box.axis[0])
            
        # Place the lid back on the box.
        # We use 'faces' for the lid (which is now a 'block' seen as square).
        dest_lid_back = place_on(box, lid, orient=('faces', box_yaw))
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant=True to allow the skirt to slide into the opening
        # without pushing the box.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
