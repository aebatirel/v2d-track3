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
        lid = sc.find('lid')
        if lid is None:
            # If not found as 'lid', it's usually the part on top of another
            on_something = [p for p in sc.parts if p.on is not None]
            if on_something:
                lid = on_something[0]
            else:
                # Fallback: the largest part that is not the toy block (smallest)
                blocks = sc.all('block')
                if len(blocks) >= 2:
                    lid = max(blocks, key=lambda p: p.length)
                else:
                    return s.fail('perception')

        # Try several distances to ensure the target is reachable for both removal and replacement.
        dest_lid_aside = None
        for dist in [0.10, 0.08, 0.06, 0.04]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.02)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')

        # pick_for for a 'lid' kind automatically targets the knob.
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)

        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # Distinguish between the toy block and the box.
        # The toy block is the smallest block.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        toy_block = min(all_blocks, key=lambda p: p.length)

        # Box is either a 'tray' or the largest remaining block.
        box = sc.find('tray')
        if box is None:
            others = [b for b in all_blocks if b != toy_block]
            if others:
                box = max(others, key=lambda b: b.length)
            else:
                return s.fail('perception')

        # Place the toy block inside.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # Box is a block; use its center and assume a thin floor (4mm).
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

        # Re-identify box and lid.
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            # Box is the largest block.
            box = max(all_blocks, key=lambda b: b.length)

        lid = sc.find('lid')
        if lid is None:
            # Search for a block that matches the lid's typical size (around 8-10cm).
            candidates = [p for p in sc.parts if p != box and 0.07 < p.length < 0.12]
            if not candidates:
                return s.fail('perception')
            lid = candidates[0]

        # Align lid to box faces.
        if box.kind == 'block' and box.box:
            box_yaw = box.box.yaw
        else:
            # For 'tray' or simple block, use az.
            box_yaw = box.az

        # Use 'faces' for a square lid to align its sides with the box's yaw.
        lid_orient = ('faces', box_yaw) if (lid.kind == 'block' and lid.box) else ('axis', box_yaw)
        
        # Use a slow descent and compliant putting to avoid dragging the box.
        dest_lid_back = place_on(box, lid, orient=lid_orient, descent_speed=0.01)

        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)

        # compliant=True allows the lid's skirt to slide into the box's opening.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
