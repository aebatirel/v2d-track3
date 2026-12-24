from lib5 import *
import numpy as np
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
        if lid is None:
            # Fallback: lid is the part that is 'on' something or is largest
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The lid is usually on the box; check if any part has .on
            on_something = [p for p in sc.parts if p.on is not None]
            if on_something:
                lid = on_something[0]
            else:
                lid = max(blocks, key=lambda p: p.length)

        if lid is None:
            return s.fail('perception')

        # Record the initial position of the box (which is under the lid)
        box_pos_initial = np.array(lid.center)

        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc)
        if dest_lid_aside is None:
            return s.fail('unreachable')

        # Use knob for pick_for by ensuring lid is kind 'lid'
        held_lid, why = pick_for(r, lid, dest_lid_aside, close_s=0.3)
        if held_lid is None:
            return s.fail(why)

        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        sc = see(r)

        # 1. Find the toy block (the small block, < 4cm)
        all_blocks = sc.all('block')
        toy_block = None
        for b in all_blocks:
            if b.length < 0.04:
                toy_block = b
                break
        
        if toy_block is None:
            # Fallback: smallest block
            if not all_blocks:
                return s.fail('perception')
            toy_block = min(all_blocks, key=lambda p: p.length)
            if toy_block.length > 0.05: # Too large to be the toy block
                return s.fail('perception')

        # 2. Find the box (the large part near the initial lid position)
        box = sc.find('tray')
        if box is None:
            # Find the large block closest to where the lid was
            large_blocks = [b for b in all_blocks if b.length > 0.06]
            if not large_blocks:
                return s.fail('perception')
            box = min(large_blocks, key=lambda b: np.linalg.norm(np.array(b.center) - box_pos_initial))

        # 3. Define destination inside the box
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # If the box is a block, check for opening or use center
            openings_list = openings(box)
            if openings_list:
                dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.01)
            else:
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

        # 1. Find the box again for alignment
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            large_blocks = [b for b in all_blocks if b.length > 0.06]
            if not large_blocks:
                return s.fail('perception')
            box = min(large_blocks, key=lambda b: np.linalg.norm(np.array(b.center) - box_pos_initial))

        # 2. Find the lid (large part near the aside position)
        aside_pos = np.array(dest_lid_aside.xy)
        all_parts = sc.parts
        lid_candidates = [p for p in all_parts if p.length > 0.06 and p != box]
        if not lid_candidates:
            return s.fail('perception')
        lid = min(lid_candidates, key=lambda p: np.linalg.norm(np.array(p.center) - aside_pos))

        # 3. Determine the box's orientation for alignment
        if box.box:
            box_yaw = box.box.yaw
        else:
            # If tray or just block without box fit, use axis
            box_yaw = math.atan2(box.axis[1], box.axis[0])

        # 4. Align the lid. Use 'faces' if it has a box fit, else 'axis'.
        if lid.box:
            lid_orient = ('faces', box_yaw)
        else:
            # Square lids always have an axis
            lid_orient = ('axis', box_yaw)

        dest_lid_back = place_on(box, lid, orient=lid_orient)

        # Pick the lid (hopefully as kind 'lid' to get the knob)
        held_lid, why = pick_for(r, lid, dest_lid_back, close_s=0.3)
        if held_lid is None:
            return s.fail(why)

        # Use compliant descent to avoid dragging the box
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

