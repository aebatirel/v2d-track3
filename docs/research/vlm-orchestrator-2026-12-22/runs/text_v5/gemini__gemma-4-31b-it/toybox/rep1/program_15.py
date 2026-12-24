from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Place the toy block into the box.
    3. Put the lid back on, aligned with the box.
    """

    # --- Phase 1: Identification ---
    with step(r, 'identify') as s:
        sc = see(r)
        
        # 1. Find the Lid
        lid = sc.find('lid')
        if lid is None:
            # Fallback: look for the part with the largest length that might be a lid
            blocks = sc.all('block')
            if blocks:
                lid = max(blocks, key=lambda p: p.length)
            else:
                return s.fail('perception')

        # 2. Find the Box
        # The lid starts on the box.
        box = lid.on
        if box is None:
            # If not on, the box is usually a 'tray' or the next largest block
            box = sc.find('tray')
            if box is None:
                others = [p for p in sc.all('block') if p != lid]
                if others:
                    box = max(others, key=lambda p: p.length)
                else:
                    return s.fail('perception')

        # 3. Find the Toy Block
        # Smallest block that isn't the box or the lid
        block_candidates = [p for p in sc.all('block') if p != box and p != lid]
        if block_candidates:
            block = min(block_candidates, key=lambda p: p.length)
        else:
            # Last resort: smallest of all blocks
            all_blocks = sc.all('block')
            if all_blocks:
                block = min(all_blocks, key=lambda p: p.length)
            else:
                return s.fail('perception')

        lid_id = lid.id
        box_id = box.id
        block_id = block.id
        s.note(lid_id=lid_id, box_id=box_id, block_id=block_id)

    # --- Phase 2: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.get(lid_id)
        if lid is None:
            return s.fail('perception')
        
        # Use a small distance to keep the lid within a reachable zone for later
        dest_lid_aside = None
        for dist in [0.06, 0.08, 0.10]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.02)
            if dest_lid_aside:
                break
        if dest_lid_aside is None:
            return s.fail('unreachable')

        # Pick for the lid (targets the knob)
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)

        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 3: Place the Toy Block ---
    with step(r, 'place_block') as s:
        sc = see(r)
        box = sc.get(box_id)
        block = sc.get(block_id)
        if box is None or block is None:
            return s.fail('perception')

        # Place block inside the box. Floor height is approx 4mm.
        if box.kind == 'tray':
            dest_block = place_in(box, block, floor=0.004)
        else:
            # For blocks, place at the center of the top face, slightly above the floor.
            dest_block = place_at(box.center, z=0.004)

        # Mid-height grasp for the block
        held_block, why = pick_for(r, block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)

        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 4: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        box = sc.get(box_id)
        lid = sc.get(lid_id)
        if box is None or lid is None:
            return s.fail('perception')

        # Box orientation is critical to prevent dragging the box
        if box.kind == 'block' and box.box:
            box_yaw = box.box.yaw
        else:
            box_yaw = box.az

        # Lid orientation should match the box faces
        lid_orient = ('faces', box_yaw) if (lid.kind == 'block' and lid.box) else ('axis', box_yaw)
        
        # Place on top of the box. Descent speed is lowered to reduce friction impact.
        dest_lid_back = place_on(box, lid, orient=lid_orient, descent_speed=0.01)

        # Use 'top' to ensure we grab the knob
        held_lid, why = pick_for(r, lid, dest_lid_back, at='top')
        if held_lid is None:
            return s.fail(why)

        # Use compliant=True to allow the lid's skirt to slide into the opening
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
