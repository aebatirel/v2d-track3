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
        # Prioritize 'lid' kind as it ensures picking by the knob.
        lid = sc.find('lid')
        if lid is None:
            # Fallback: the lid is usually the largest block if not seen as a lid.
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            lid = max(blocks, key=lambda p: p.length)
        
        # Place lid aside to clear the box.
        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # pick_for on 'lid' kind picks the knob; on 'block' it picks the sides.
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # Identify the box (either as a 'tray' or the largest remaining 'block').
        tray = sc.find('tray')
        blocks = sc.all('block')
        if tray:
            box = tray
        elif blocks:
            box = max(blocks, key=lambda p: p.length)
        else:
            return s.fail('perception')
        
        # Identify the toy block: it is the smallest block (around 2.5cm).
        # Filter out the box and any other large parts.
        candidates = [b for b in blocks if b != box and b.length < 0.05]
        if not candidates:
            # Fallback: if filtering is too strict, just the smallest block that isn't the box.
            candidates = [b for b in blocks if b != box]
        
        if not candidates:
            return s.fail('perception')
        
        toy_block = min(candidates, key=lambda p: p.length)
        
        # Define destination inside the box.
        if box.kind == 'tray':
            # Floor height given as 4mm.
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # If the box is a 'block', look for the top opening.
            openings_list = openings(box)
            if openings_list:
                # The block fits into the largest opening.
                dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.01)
            else:
                # Final fallback: place at the center of the block.
                dest_block = place_at(box.center, z=0.004, hover=box.top + 0.05)
        
        # Use mid-height grasp for the toy block.
        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the lid again near the aside location.
        lid = sc.find('lid', near=dest_lid_aside.xy, within=0.15)
        if lid is None:
            lid = sc.find('block', near=dest_lid_aside.xy, within=0.15)
        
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
        
        # Determine the box's orientation for the lid's alignment.
        # The lid's plate must line up with the box's square rim.
        box_yaw = 0.0
        if box.box:
            box_yaw = box.box.yaw
        elif box.axis is not None:
            box_yaw = math.atan2(box.axis[1], box.axis[0])
            
        # Align the lid's long axis (which for a square is just one of the sides) with the box.
        # ('axis', box_yaw) works for any Part, including 'lid' or 'block'.
        dest_lid_back = place_on(box, lid, orient=('axis', box_yaw))
        
        # Pick the lid. If it's seen as 'lid', it will grasp the knob.
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant descent to let the lid's skirt slide into the box without moving it.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

