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
        # Identification: Lid is either a 'lid' or the part on top of the box
        lid = sc.find('lid')
        if lid is None:
            on_something = [p for p in sc.parts if p.on is not None]
            if on_something:
                lid = on_something[0]
            else:
                # Fallback: largest part that is not the toy block
                blocks = sc.all('block')
                if len(blocks) >= 2:
                    lid = max(blocks, key=lambda p: p.length)
                else:
                    return s.fail('perception')

        # Identify the box now to ensure we don't place the lid on top of the block's area
        box = sc.find('tray')
        if box is None:
            others = [p for p in sc.parts if p != lid]
            if others:
                box = max(others, key=lambda p: p.length)

        # Try a smaller distance for place_aside to keep the lid within easy reach
        # for both removal and subsequent replacement.
        dest_lid_aside = None
        for dist in [0.07, 0.06, 0.05]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.02)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')

        # pick_for for 'lid' targets the knob.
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
        # Box is usually 'tray' or the largest remaining block.
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception')
            # The box is likely the largest block
            box = max(all_blocks, key=lambda b: b.length)

        # Toy block is the smallest block that isn't the box or the lid.
        all_blocks = sc.all('block')
        toy_candidates = [b for b in all_blocks if b != box]
        # Also exclude the lid if it was seen as a block
        lid_now = sc.find('lid')
        if lid_now:
            toy_candidates = [b for b in toy_candidates if b != lid_now]
            
        if not toy_candidates:
            # Fallback to simply the smallest block
            if not all_blocks: return s.fail('perception')
            toy_block = min(all_blocks, key=lambda b: b.length)
        else:
            toy_block = min(toy_candidates, key=lambda b: b.length)

        # Place the toy block inside.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # Box is a block; use its center and a low z (4mm floor).
            dest_block = place_at(box.center, z=0.004)

        # Grip the block mid-height.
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
            box = max(all_blocks, key=lambda b: b.length)

        lid = sc.find('lid')
        if lid is None:
            # Lid should be the part we placed aside.
            candidates = [p for p in sc.parts if p != box]
            if not candidates:
                return s.fail('perception')
            # The lid is generally larger than the toy block.
            lid = max(candidates, key=lambda p: p.length)

        # Determine box orientation for alignment.
        if box.kind == 'block' and box.box:
            box_yaw = box.box.yaw
        else:
            box_yaw = box.az

        # Use 'faces' if the lid is seen as a block, otherwise 'axis'.
        # Since it's a square lid, we want its sides aligned with the box.
        lid_orient = ('faces', box_yaw) if (lid.kind == 'block' and lid.box) else ('axis', box_yaw)
        
        # Place on top of the box with slow descent and compliant movement
        # to allow the skirt to slide in without dragging the box.
        dest_lid_back = place_on(box, lid, orient=lid_orient, descent_speed=0.01)

        # We specify at='top' to ensure the knob is picked.
        held_lid, why = pick_for(r, lid, dest_lid_back, at='top')
        if held_lid is None:
            return s.fail(why)

        # compliant=True is crucial for the lid's skirt to fit the box opening.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

