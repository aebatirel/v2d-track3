from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Place the toy block into the box.
    3. Put the lid back on, aligned with the box.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        
        # The lid is usually seen as 'lid'. If not, it's the part on top of another.
        lid = sc.find('lid')
        if lid is None:
            on_something = [p for p in sc.parts if p.on is not None]
            if on_something:
                lid = on_something[0]
            else:
                # Fallback to the largest part (excluding the tiny toy block)
                blocks = sc.all('block')
                if blocks:
                    lid = max(blocks, key=lambda p: p.length)
                else:
                    return s.fail('perception')

        # Place the lid aside at a distance that is generally reachable 
        # for both removing and replacing.
        dest_lid_aside = place_aside(r, lid, dist=0.08, scene=sc, clear_r=0.03)
        if dest_lid_aside is None:
            # Try a slightly different distance if the first fails
            dest_lid_aside = place_aside(r, lid, dist=0.06, scene=sc, clear_r=0.02)
            if dest_lid_aside is None:
                return s.fail('unreachable')

        # pick_for uses the knob automatically if the part kind is 'lid'
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)

        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # Identification:
        # Toy block is the smallest block.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        toy_block = min(all_blocks, key=lambda p: p.length)

        # Box is either a 'tray' or the largest block that isn't the toy block.
        box = sc.find('tray')
        if box is None:
            others = [b for b in all_blocks if b != toy_block]
            if others:
                box = max(others, key=lambda b: b.length)
            else:
                return s.fail('perception')

        # Determine destination inside the box.
        # place_in requires 'tray' or 'cup'. If box is a 'block', we use place_at.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # Use the center of the box and a small height (4mm floor).
            dest_block = place_at(box.center, z=0.004)

        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)

        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)

        # Find the box and the lid again.
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            # Box is the largest block.
            box = max(all_blocks, key=lambda b: b.length)

        # Lid is the 'lid' part or the part that isn't the box and is reasonably large.
        lid = sc.find('lid')
        if lid is None:
            # Look for a part roughly 8-9 cm wide.
            candidates = [p for p in sc.parts if p != box and 0.07 < p.length < 0.11]
            if not candidates:
                return s.fail('perception')
            lid = candidates[0]

        # Determine the box's orientation for alignment.
        # Lid must align with the box's square faces.
        if box.kind == 'block' and box.box:
            box_yaw = box.box.yaw
        else:
            box_yaw = box.az

        # a square lid fits in any of its four quarter turns.
        lid_orient = ('faces', box_yaw) if (lid.kind == 'block' and lid.box) else ('axis', box_yaw)
        
        dest_lid_back = place_on(box, lid, orient=lid_orient)

        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)

        # Use compliant descent to avoid dragging the box if there's a minor offset.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.4)
        if why:
            return s.fail(why)

    return None

