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
    # The lid rests on the box. The box might be occluded by the lid 
    # and not seen as a separate part until the lid is removed.
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if not lid:
            return s.fail('perception')
        
        # Determine a place to put the lid aside.
        # Lid is a square plate, roughly 8cm. dist=0.15 should be safe.
        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick lid by its knob.
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        # Put lid aside.
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # Now that the lid is gone, the box should be visible.
        # The box is a square block (7.2-8.2 cm), toy block is smaller (2.2-2.7 cm).
        all_blocks = sc.all('block')
        if len(all_blocks) < 2:
            # If only one block is seen, we might have a perception problem.
            # But the toy block and box should both be seen now.
            return s.fail('perception')
        
        # Identify parts by size.
        toy_block = min(all_blocks, key=lambda p: p.length)
        box = max(all_blocks, key=lambda p: p.length)
        
        # Find the opening (the top of the box).
        openings_list = openings(box)
        if not openings_list:
            # Fallback: use the center of the box as the destination.
            # Since place_in requires 'tray' or 'cup', we use place_at.
            dest_block = place_at(box.center, z=0.004, hover=box.top + 0.05)
        else:
            # Use the largest opening found.
            # depth=0.01 m lets it drop into the box.
            dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.01)
        
        # Pick the toy block.
        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
            
        # Put the block in the box.
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # The lid was placed aside. It might now be seen as a 'block' or 'lid'.
        lid = sc.find('lid')
        if lid is None:
            # Look for a block near the place we put the lid.
            lid = sc.find('block', near=dest_lid_aside.xy, within=0.05)
        
        # Box is the largest block.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        box = max(all_blocks, key=lambda p: p.length)
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # To avoid dragging the box, the lid must be aligned with the box's sides.
        # The lid is square, box is square. Use box's yaw for alignment.
        box_yaw = 0.0
        if box.box:
            box_yaw = box.box.yaw
        elif box.axis is not None:
            box_yaw = math.atan2(box.axis[1], box.axis[0])
            
        # Place lid on box, aligned to its faces.
        dest_lid_back = place_on(box, lid, orient=('faces', box_yaw))
        
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant=True to let the lid's skirt find the box opening.
        # This prevents the arm from pushing the box if there is a slight offset.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

