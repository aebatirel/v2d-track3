from lib5 import *
import math

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Place the toy block inside the box.
    3. Put the lid back on, aligned with the box.
    """

    # --- Phase 1: Identify and Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if not lid:
            return s.fail('perception')
        
        # We track identities to avoid confusion between lid, box, and toy block
        lid_id = lid.id
        
        # Identify toy block and box from the initial look
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        # Toy block is the smallest block
        toy_block_part = min(all_blocks, key=lambda p: p.length)
        toy_block_id = toy_block_part.id
        
        # Box is either a tray or the larger remaining block
        box_part = sc.find('tray')
        if box_part is None:
            remaining_blocks = [p for p in all_blocks if p.id != toy_block_id]
            if not remaining_blocks:
                return s.fail('perception')
            box_part = max(remaining_blocks, key=lambda p: p.length)
        box_id = box_part.id

        # Place lid aside to clear the opening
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
        
        # Use tracked IDs to find the parts again, with fallbacks
        toy_block = sc.get(toy_block_id) or min(sc.all('block'), key=lambda p: p.length)
        box = sc.get(box_id) or sc.find('tray') or max(sc.all('block'), key=lambda p: p.length)
        
        if not toy_block or not box:
            return s.fail('perception')

        # Determine the destination for the block
        if box.kind == 'tray':
            # floor=0.004 as per task description (walls and floor 4mm thick)
            dest_block = place_in(box, toy_block, floor=0.004)
        else: 
            # If the box is a block, find the opening in its top face
            openings_list = openings(box)
            if not openings_list:
                return s.fail('perception')
            # Largest opening is the box's top
            dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.02)
        
        # Use at='mid' to ensure we grip the toy cube in the middle
        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Put the lid back on ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the lid again. It might be seen as a 'block' now that it's lying aside.
        lid = sc.get(lid_id) or sc.find('lid')
        if lid is None:
            # Fallback: it's the medium-sized block that isn't the box or the toy
            all_parts = sc.all('block')
            candidates = [p for p in all_parts if p.id != box_id and p.id != toy_block_id]
            if candidates:
                lid = max(candidates, key=lambda p: p.length)
        
        # Re-identify box for its current pose
        box = sc.get(box_id) or sc.find('tray') or max(sc.all('block'), key=lambda p: p.length)
        
        if not lid or not box:
            return s.fail('perception')
        
        # Determine the box's yaw for alignment. 
        # A square box aligned with the axis allows the skirt to fit.
        if box.kind == 'block' and box.box:
            box_yaw = box.box.yaw
        elif box.axis is not None:
            box_yaw = math.atan2(box.axis[1], box.axis[0])
        else:
            box_yaw = 0.0
        
        # Place the lid on top of the box, aligned with the box's axis
        dest_lid_back = place_on(box, lid, orient=('axis', box_yaw))
        
        # pick_for on a 'lid' typically targets the knob
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True allows the skirt to find the opening without dragging the box
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
