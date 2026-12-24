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
        # Identification:
        # The lid should be the 'lid' part.
        lid = sc.find('lid')
        if lid is None:
            # Fallback: if not seen as 'lid', look for the part on top of something
            on_something = [p for p in sc.parts if p.on is not None]
            if on_something:
                lid = on_something[0]
            else:
                # Try the largest block
                blocks = sc.all('block')
                if blocks:
                    lid = max(blocks, key=lambda p: p.length)
                else:
                    return s.fail('perception')

        # We need the box's position. If the box is not seen, it's likely
        # because the lid is covering it perfectly.
        # Store the current position as the estimated box center.
        box_center_est = lid.center
        box_yaw_est = lid.az # Fallback yaw

        # Identify toy block to avoid placing lid on it
        all_blocks = sc.all('block')
        toy_block_initial = None
        if all_blocks:
            toy_block_initial = min(all_blocks, key=lambda p: p.length)

        # Place lid aside. Use a smaller distance to stay within reach.
        # clear_r=0.03 is safer than 0.06 to find a spot.
        dest_lid_aside = place_aside(r, lid, dist=0.1, scene=sc, clear_r=0.03)
        if dest_lid_aside is None:
            # If 0.1 fails, try an even smaller distance
            dest_lid_aside = place_aside(r, lid, dist=0.07, scene=sc, clear_r=0.02)
            if dest_lid_aside is None:
                return s.fail('unreachable')

        # Pick lid by knob. pick_for uses knob if kind is 'lid'.
        held_lid, why = pick_for(r, lid, dest_lid_aside, close_s=0.3)
        if held_lid is None:
            return s.fail(why)

        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        # Look again to find the box now that the lid is gone
        sc = see(r)
        
        # 1. Find the toy block (the smallest block)
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        toy_block = min(all_blocks, key=lambda p: p.length)

        # 2. Find the box
        # The box is likely a 'tray' or the largest remaining block.
        box = sc.find('tray')
        if box is None:
            others = [b for b in all_blocks if b != toy_block]
            if others:
                box = max(others, key=lambda b: b.length)
        
        # 3. Define destination inside the box
        if box is not None:
            # Use place_in for trays or block boxes
            # Floor is 4mm per task description.
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # Absolute fallback: use the stored estimated center
            dest_block = place_at(box_center_est, z=0.004, hover=0.1)

        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)

        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)

        # 1. Find the box and the lid again
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            # The box is the largest block
            box = max(all_blocks, key=lambda b: b.length)

        # The lid is the 'lid' part or the other large block
        lid = sc.find('lid')
        if lid is None:
            all_parts = sc.parts
            lid_candidates = [p for p in all_parts if p != box and p.length > 0.06]
            if not lid_candidates:
                return s.fail('perception')
            lid = lid_candidates[0]

        # 2. Determine the box's orientation for alignment
        # The lid must be aligned with the box's square faces.
        if box.box:
            box_yaw = box.box.yaw
        else:
            box_yaw = box.az

        # 3. Align the lid.
        # If the lid is a block, 'faces' is the most accurate. 
        # Otherwise, use 'axis' to align the long side of the square.
        if lid.kind == 'block' and lid.box:
            lid_orient = ('faces', box_yaw)
        else:
            lid_orient = ('axis', box_yaw)

        dest_lid_back = place_on(box, lid, orient=lid_orient)

        # Pick the lid (using knob if possible)
        held_lid, why = pick_for(r, lid, dest_lid_back, close_s=0.3)
        if held_lid is None:
            return s.fail(why)

        # Use compliant descent to avoid dragging the box if there is a slight offset,
        # and wait a bit to ensure it's settled.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

