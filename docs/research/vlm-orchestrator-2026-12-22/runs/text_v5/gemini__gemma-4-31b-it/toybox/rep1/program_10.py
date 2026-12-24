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
        # The lid is the part with kind 'lid'.
        # The box is the part it is 'on', or the largest block/tray.
        # The toy block is the smallest block.
        lid = sc.find('lid')
        if lid is None:
            # Fallback: if not identified as 'lid', it's the large part that is 'on' something
            on_something = [p for p in sc.parts if p.on is not None]
            if on_something:
                lid = on_something[0]
            else:
                blocks = sc.all('block')
                if blocks:
                    lid = max(blocks, key=lambda p: p.length)
                else:
                    return s.fail('perception')

        # Identify toy block to avoid placing lid on it
        toy_block_initial = None
        all_blocks = sc.all('block')
        if all_blocks:
            toy_block_initial = min(all_blocks, key=lambda p: p.length)

        # Place lid aside, ensuring we don't put it on the toy block
        # Pass the current scene and a clear radius to avoid other parts
        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc, clear_r=0.06)
        if dest_lid_aside is None:
            return s.fail('unreachable')

        # Pick lid by knob. pick_for uses knob if kind is 'lid'.
        # If it's a 'block', we might need to be careful, but usually it's identified as 'lid'.
        held_lid, why = pick_for(r, lid, dest_lid_aside, close_s=0.3)
        if held_lid is None:
            return s.fail(why)

        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # 1. Find the toy block (the smallest block)
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        toy_block = min(all_blocks, key=lambda p: p.length)
        if toy_block.length > 0.04:
            # This might be the box; check if there's another smaller block
            # but usually the smallest one is the toy.
            pass

        # 2. Find the box
        box = sc.find('tray')
        if box is None:
            # The box is the largest remaining block
            others = [b for b in all_blocks if b != toy_block]
            if not others:
                return s.fail('perception')
            box = max(others, key=lambda b: b.length)

        # 3. Define destination inside the box
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # If the box is a block, use its center and height
            # A square box should have a box record.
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

        # 1. Find the box and the lid again
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            box = max(all_blocks, key=lambda b: b.length)

        # The lid is the large part that is not the box
        all_parts = sc.parts
        lid_candidates = [p for p in all_parts if p != box and p.length > 0.06]
        if not lid_candidates:
            return s.fail('perception')
        lid = lid_candidates[0]

        # 2. Determine the box's orientation for alignment
        # The lid's skirt must be aligned with the box's square faces.
        if box.box:
            box_yaw = box.box.yaw
        else:
            # Use az as a fallback for orientation
            box_yaw = box.az

        # 3. Align the lid. 
        # 'axis' aligns the long axis. For a square lid, this aligns one side.
        # We use 'axis' because 'faces' only works on Part.kind == 'block'.
        # If the lid is seen as a 'block', 'faces' is better.
        if lid.kind == 'block' and lid.box:
            lid_orient = ('faces', box_yaw)
        else:
            lid_orient = ('axis', box_yaw)

        dest_lid_back = place_on(box, lid, orient=lid_orient)

        # Pick the lid
        held_lid, why = pick_for(r, lid, dest_lid_back, close_s=0.3)
        if held_lid is None:
            return s.fail(why)

        # Use compliant descent to avoid dragging the box and a slight wait
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

